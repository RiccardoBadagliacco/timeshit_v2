from __future__ import annotations

import datetime as dt
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from sqlalchemy import Connection, Engine, func, select, text
from sqlalchemy.orm import Session

from app.db_locks import lock_exclusive_for_porting
from app.gamification import (
    EntryFact,
    SeasonConfig,
    load_season_config,
    map_legacy_entry,
    sanitize_legacy_coords,
)
from app.gamification.config import SeasonConfigNotFound
from app.gamification.engine import weight_of
from app.models import AppUser, PoopEntry, Season, UserAchievement, UserSeasonStats
from app.models.entry import DELETED_BY_PORTING, DELETED_BY_USER
from app.porting.report import PortReport
from app.services.recompute import apply_recompute, entry_fact
from app.services.season_catalog import sync_season_catalog

Row = dict[str, Any]

PROFILE_FIELDS = ("username", "first_name", "photo_url")


@dataclass(frozen=True, slots=True)
class SourceData:
    users: list[Row]
    entries: list[Row]
    unlocks: list[Row]


def read_source(conn: Connection) -> SourceData:
    def rows(sql: str) -> list[Row]:
        return [dict(r) for r in conn.execute(text(sql)).mappings()]

    return SourceData(
        users=rows(
            'SELECT id, telegram_id, username, first_name, photo_url FROM "user" ORDER BY id'
        ),
        entries=rows(
            "SELECT id, user_id, consistency, size, location, note, xp_awarded, created_at,"
            " lat, lng, accuracy FROM poopentry ORDER BY id"
        ),
        unlocks=rows(
            "SELECT id, user_id, achievement_id, unlocked_at FROM userachievement"
            " ORDER BY unlocked_at, id"
        ),
    )


def _read_readonly(source_engine: Engine) -> SourceData:
    with source_engine.connect() as conn:
        # One snapshot for users, entries and unlocks even while the legacy bot keeps writing.
        conn.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
        try:
            return read_source(conn)
        finally:
            conn.rollback()


def _utc(naive: dt.datetime) -> dt.datetime:
    # Legacy wrote datetime.utcnow(): naive values are UTC.
    return naive.replace(tzinfo=dt.UTC) if naive.tzinfo is None else naive


def _assign(obj: Any, values: Row) -> bool:
    changed = False
    for key, value in values.items():
        if getattr(obj, key) != value:
            setattr(obj, key, value)
            changed = True
    return changed


class _Seasons:
    def __init__(self, session: Session) -> None:
        self.all = list(session.scalars(select(Season).order_by(Season.starts_at)))
        self.by_id = {s.id: s for s in self.all}
        self._cfg: dict[int, SeasonConfig | None] = {}

    def at(self, moment: dt.datetime) -> Season | None:
        for s in self.all:
            if s.starts_at <= moment < s.ends_at:
                return s
        return None

    def config(self, season: Season) -> SeasonConfig | None:
        if season.year not in self._cfg:
            try:
                self._cfg[season.year] = load_season_config(season.year)
            except SeasonConfigNotFound:
                self._cfg[season.year] = None
        return self._cfg[season.year]


def _port_users(session: Session, src: SourceData, report: PortReport) -> dict[int, AppUser]:
    changes = report.tables["app_user"]
    users = list(session.scalars(select(AppUser)))
    by_legacy = {u.legacy_id: u for u in users if u.legacy_id is not None}
    by_telegram = {u.telegram_id: u for u in users}
    mapped: dict[int, AppUser] = {}
    for row in src.users:
        user = by_legacy.get(row["id"]) or by_telegram.get(row["telegram_id"])
        if user is None:
            user = AppUser(
                legacy_id=row["id"],
                telegram_id=row["telegram_id"],
                is_member=True,
                **{f: row[f] for f in PROFILE_FIELDS},
            )
            session.add(user)
            changes.inserted += 1
        else:
            # v3 may have edited the profile since: legacy only fills fields that are still empty.
            values: Row = {"legacy_id": row["id"], "telegram_id": row["telegram_id"]}
            values |= {
                f: row[f] for f in PROFILE_FIELDS if getattr(user, f) is None and row[f] is not None
            }
            if _assign(user, values):
                changes.updated += 1
        mapped[row["id"]] = user
    session.flush()
    return mapped


def _plan_entries(
    src: SourceData, users: dict[int, AppUser], seasons: _Seasons, report: PortReport
) -> dict[int, Row]:
    planned: dict[int, Row] = {}
    for row in src.entries:
        user = users.get(row["user_id"])
        if user is None:
            report.skipped["entry_unknown_user"] += 1
            continue
        occurred_at = _utc(row["created_at"])
        season = seasons.at(occurred_at)
        if season is None:
            report.skipped["entry_no_season"] += 1
            continue
        cfg = seasons.config(season)
        if cfg is None:
            report.skipped["entry_no_season_config"] += 1
            continue
        try:
            consistency, size, shape, location = map_legacy_entry(
                row["consistency"], row["size"], row["location"]
            )
        except ValueError:
            consistency = None
        if consistency is None or size is None or location is None:
            report.skipped["entry_unmappable"] += 1
            continue
        lat, lng, accuracy = sanitize_legacy_coords(
            location, row["lat"], row["lng"], row["accuracy"]
        )
        if lat is None and lng is None and (row["lat"] is not None or row["lng"] is not None):
            report.home_coords_dropped += 1
        if (lat is None) != (lng is None):
            report.skipped["coords_incomplete"] += 1
            lat = lng = accuracy = None
        planned[row["id"]] = {
            "user_id": user.id,
            "season_id": season.id,
            "occurred_at": occurred_at,
            "consistency": consistency,
            "size": size,
            "shape": shape,
            "location": location,
            "note": row["note"],
            "lat": lat,
            "lng": lng,
            "accuracy": accuracy,
            "xp_awarded": row["xp_awarded"],
            "weight_g": weight_of(cfg, size),
        }
        report.entries[season.year] = report.entries.get(season.year, 0) + 1
    return planned


def _plan_unlocks(
    src: SourceData, users: dict[int, AppUser], seasons: _Seasons, report: PortReport
) -> dict[tuple[int, int, str], dt.datetime]:
    planned: dict[tuple[int, int, str], dt.datetime] = {}
    for row in src.unlocks:
        user = users.get(row["user_id"])
        if user is None:
            report.skipped["achievement_unknown_user"] += 1
            continue
        unlocked_at = _utc(row["unlocked_at"])
        season = seasons.at(unlocked_at)
        cfg = seasons.config(season) if season else None
        if season is None or cfg is None:
            report.skipped["achievement_no_season"] += 1
            continue
        code = row["achievement_id"]
        if code not in {a.code for a in cfg.achievements}:
            report.skipped["unknown_achievement"] += 1
            continue
        key = (user.id, season.id, code)
        if key in planned:
            report.skipped["achievement_duplicate"] += 1
            continue
        planned[key] = unlocked_at
    return planned


def _port_season_configs(
    session: Session, seasons: _Seasons, season_ids: set[int], report: PortReport
) -> None:
    for sid in sorted(season_ids):
        season = seasons.by_id[sid]
        cfg = seasons.config(season)
        if cfg is None:
            continue
        changes = sync_season_catalog(session, season, cfg, overwrite=True)
        report.tables["season"].updated += changes.season_updated
        report.tables["achievement_def"].inserted += changes.defs_inserted
        report.tables["achievement_def"].updated += changes.defs_updated
    session.flush()


def _port_entries(
    session: Session, planned: dict[int, Row], now: dt.datetime, report: PortReport
) -> None:
    changes = report.tables["poop_entry"]
    existing = {
        e.legacy_id: e
        for e in session.scalars(select(PoopEntry).where(PoopEntry.legacy_id.isnot(None)))
    }
    for legacy_id, values in planned.items():
        entry = existing.get(legacy_id)
        if entry is None:
            session.add(PoopEntry(legacy_id=legacy_id, created_at=values["occurred_at"], **values))
            changes.inserted += 1
            continue
        if entry.deleted_by == DELETED_BY_USER:
            report.skipped["entry_deleted_by_user"] += 1
            continue
        moved = (entry.lat, entry.lng) != (values["lat"], values["lng"])
        changed = _assign(entry, values)
        if moved:
            entry.city_id = entry.country_code = entry.geo_resolved_at = None
        if entry.deleted_at is not None:
            entry.deleted_at = None
            entry.deleted_by = None
            changes.restored += 1
        elif changed:
            changes.updated += 1
    for legacy_id, entry in existing.items():
        if legacy_id not in planned and entry.deleted_at is None:
            entry.deleted_at = now
            entry.deleted_by = DELETED_BY_PORTING
            changes.deleted += 1
    session.flush()


def _port_legacy_unlocks(
    session: Session, planned: dict[tuple[int, int, str], dt.datetime], report: PortReport
) -> None:
    changes = report.tables["user_achievement"]
    existing = {
        (ua.user_id, ua.season_id, ua.code): ua for ua in session.scalars(select(UserAchievement))
    }
    for key, unlocked_at in planned.items():
        row = existing.get(key)
        values = {"source": "legacy", "unlocked_at": unlocked_at}
        if row is None:
            user_id, season_id, code = key
            session.add(UserAchievement(user_id=user_id, season_id=season_id, code=code, **values))
            changes.inserted += 1
        elif _assign(row, values):
            changes.updated += 1
    session.flush()


def _recompute(
    session: Session,
    seasons: _Seasons,
    season_ids: set[int],
    now: dt.datetime,
    report: PortReport,
) -> None:
    facts: dict[tuple[int, int], list[EntryFact]] = defaultdict(list)
    for e in session.scalars(
        select(PoopEntry).where(PoopEntry.season_id.in_(season_ids), PoopEntry.deleted_at.is_(None))
    ):
        facts[(e.user_id, e.season_id)].append(entry_fact(e))
    stats = {
        (s.user_id, s.season_id): s
        for s in session.scalars(
            select(UserSeasonStats).where(UserSeasonStats.season_id.in_(season_ids))
        )
    }
    unlocks: dict[tuple[int, int], list[UserAchievement]] = defaultdict(list)
    for ua in session.scalars(
        select(UserAchievement).where(UserAchievement.season_id.in_(season_ids))
    ):
        unlocks[(ua.user_id, ua.season_id)].append(ua)

    stat_changes = report.tables["user_season_stats"]
    ach_changes = report.tables["user_achievement"]
    for key in sorted(facts.keys() | stats.keys() | unlocks.keys()):
        user_id, season_id = key
        season = seasons.by_id[season_id]
        cfg = seasons.config(season)
        if cfg is None:
            continue
        result = apply_recompute(
            session,
            cfg,
            season,
            user_id,
            facts.get(key, []),
            stats.get(key),
            unlocks.get(key, []),
            now,
        )
        stat_changes.inserted += result.stats_inserted
        stat_changes.updated += result.stats_updated
        ach_changes.inserted += len(result.new_unlocks)
        ach_changes.deleted += len(result.removed_unlocks)
    session.flush()


def _count_unlocks(session: Session, report: PortReport) -> None:
    q = (
        select(Season.year, UserAchievement.source, func.count())
        .join(Season, Season.id == UserAchievement.season_id)
        .group_by(Season.year, UserAchievement.source)
    )
    for year, source, n in session.execute(q):
        report.unlocks.setdefault(year, {"legacy": 0, "engine": 0})[source] = n


def port_legacy(source_engine: Engine, target_session: Session, *, now: dt.datetime) -> PortReport:
    """Idempotent legacy -> v3 import. Only flushes: the caller owns commit/rollback."""
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    report = PortReport()
    session = target_session
    lock_exclusive_for_porting(session)
    src = _read_readonly(source_engine)
    seasons = _Seasons(session)

    users = _port_users(session, src, report)
    planned_entries = _plan_entries(src, users, seasons, report)
    planned_unlocks = _plan_unlocks(src, users, seasons, report)

    involved = {v["season_id"] for v in planned_entries.values()}
    involved |= {sid for _, sid, _ in planned_unlocks}
    involved |= set(
        session.scalars(
            select(PoopEntry.season_id).where(PoopEntry.legacy_id.isnot(None)).distinct()
        )
    )

    _port_season_configs(session, seasons, involved, report)
    _port_entries(session, planned_entries, now, report)
    _port_legacy_unlocks(session, planned_unlocks, report)
    _recompute(session, seasons, involved, now, report)
    _count_unlocks(session, report)
    return report
