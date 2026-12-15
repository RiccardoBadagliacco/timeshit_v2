from __future__ import annotations

import datetime as dt
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.gamification import (
    EntryFact,
    SeasonConfig,
    SeasonStats,
    compute_stats,
    evaluate_achievements,
    load_season_config,
)
from app.models import PoopEntry, Season, UserAchievement, UserSeasonStats

# Namespace of the per-user advisory lock. It is the first int4 of the two-key form, which lives
# in a key space apart from the single-bigint WRITE_LOCK_KEY of app.db_locks.
USER_LOCK_NAMESPACE = 0x504C4F47


@dataclass(frozen=True, slots=True)
class RecomputeResult:
    stats: SeasonStats
    new_unlocks: tuple[str, ...] = ()
    removed_unlocks: tuple[str, ...] = ()
    stats_inserted: bool = False
    stats_updated: bool = False
    entries: tuple[EntryFact, ...] = ()


def lock_user_for_write(session: Session, user_id: int) -> None:
    """Serialise the writes of one user: each recompute must see the previous one committed."""
    session.execute(
        text("SELECT pg_advisory_xact_lock(CAST(:ns AS integer), CAST(:uid AS integer))"),
        {"ns": USER_LOCK_NAMESPACE, "uid": user_id},
    )


def entry_fact(e: PoopEntry) -> EntryFact:
    return EntryFact(
        occurred_at=e.occurred_at,
        local_date=e.local_date,
        consistency=e.consistency,
        size=e.size,
        shape=e.shape,
        location=e.location,
        lat=e.lat,
        lng=e.lng,
        xp_awarded=e.xp_awarded,
        weight_g=e.weight_g,
        id=e.id,
        country_code=e.country_code,
    )


def _assign(obj: Any, values: dict[str, Any]) -> bool:
    changed = False
    for key, value in values.items():
        if getattr(obj, key) != value:
            setattr(obj, key, value)
            changed = True
    return changed


def apply_recompute(
    session: Session,
    cfg: SeasonConfig,
    season: Season,
    user_id: int,
    entries: Sequence[EntryFact],
    stats_row: UserSeasonStats | None,
    unlock_rows: Sequence[UserAchievement],
    now: dt.datetime,
) -> RecomputeResult:
    """Align stats and engine unlocks of one (user, season) with `entries` (live entries only).

    Legacy unlocks are never touched: they are inputs, not derived data. The caller flushes.
    """
    last_day = (season.ends_at - dt.timedelta(microseconds=1)).astimezone(cfg.tz).date()
    today = min(now.astimezone(cfg.tz).date(), last_day)
    st = compute_stats(cfg, entries, today=today)
    values = {
        "total": st.total,
        "xp": st.xp,
        "weight_g": st.weight_g,
        "streak_cur": st.streak_cur,
        "streak_max": st.streak_max,
        "counts": st.to_counts(),
        "last_at": st.last_at,
    }
    stats_inserted = stats_updated = False
    if stats_row is None:
        if entries:
            session.add(UserSeasonStats(user_id=user_id, season_id=season.id, **values))
            stats_inserted = True
    else:
        stats_updated = _assign(stats_row, values)

    legacy_codes = {ua.code for ua in unlock_rows if ua.source == "legacy"}
    engine_rows = {ua.code: ua for ua in unlock_rows if ua.source == "engine"}
    valid = {u.code: u for u in evaluate_achievements(cfg, entries, legacy_codes)}
    new_unlocks = []
    for code, unlock in valid.items():
        if code not in engine_rows:
            session.add(
                UserAchievement(
                    user_id=user_id,
                    season_id=season.id,
                    code=code,
                    unlocked_at=unlock.unlocked_at,
                    source="engine",
                )
            )
            new_unlocks.append(code)
    removed_unlocks = []
    for code, ua in engine_rows.items():
        if code not in valid:
            session.delete(ua)
            removed_unlocks.append(code)
    return RecomputeResult(
        stats=st,
        new_unlocks=tuple(new_unlocks),
        removed_unlocks=tuple(removed_unlocks),
        stats_inserted=stats_inserted,
        stats_updated=stats_updated,
    )


def recompute_user_season(
    session: Session, user_id: int, season: Season, now: dt.datetime
) -> RecomputeResult:
    """Recompute stats and engine unlocks of one user in one season from its live entries.

    The caller owns the transaction and must already hold `lock_user_for_write`.
    """
    cfg = load_season_config(season.year)
    entries = [
        entry_fact(e)
        for e in session.scalars(
            select(PoopEntry).where(
                PoopEntry.user_id == user_id,
                PoopEntry.season_id == season.id,
                PoopEntry.deleted_at.is_(None),
            )
        )
    ]
    stats_row = session.get(UserSeasonStats, (user_id, season.id))
    unlock_rows = list(
        session.scalars(
            select(UserAchievement).where(
                UserAchievement.user_id == user_id, UserAchievement.season_id == season.id
            )
        )
    )
    result = apply_recompute(session, cfg, season, user_id, entries, stats_row, unlock_rows, now)
    session.flush()
    return replace(result, entries=tuple(entries))
