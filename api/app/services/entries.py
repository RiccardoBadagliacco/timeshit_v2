from __future__ import annotations

import calendar
import datetime as dt
import logging
import re
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, TypeVar

from sqlalchemy import exists, func, literal, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db_locks import is_lock_timeout, lock_shared_for_app_write
from app.gamification import SeasonConfig, SeasonStats, compute_xp, load_season_config
from app.gamification.engine import weight_of
from app.gamification.trophies import trophy_progress
from app.models import Outbox, PoopEntry, Season, UserAchievement
from app.models.entry import DELETED_BY_USER
from app.schemas.entries import EntryCreate
from app.services.achievements import TargetInfo, build_targets
from app.services.places import resolve_place
from app.services.recompute import (
    RecomputeResult,
    lock_user_for_write,
    recompute_user_season,
)
from app.services.reminder_rules import ROME
from app.services.reminders import enqueue_overtakes
from app.services.season_catalog import ensure_season_catalog
from app.services.seasons import SeasonNotFound, current_season, is_writable

logger = logging.getLogger(__name__)

TAG_SLUG = re.compile(r"[a-z0-9_-]+")
UNLOCK_EVENT = "achievement_unlocked"

# Bounds how long a write waits for an advisory lock (e.g. while porting holds the exclusive one)
# before the request is answered with 503 instead of tying up a worker and a DB connection.
WRITE_LOCK_TIMEOUT = "5s"
WRITE_RETRY_AFTER_S = 5

T = TypeVar("T")


class EntryError(Exception):
    code = "entry_error"


class SeasonClosed(EntryError):
    code = "season_closed"


class SeasonArchived(EntryError):
    code = "season_archived"


class EntryNotFound(EntryError):
    code = "entry_not_found"


class IdempotencyKeyReused(EntryError):
    code = "idempotency_key_reused"


class WriteBusy(EntryError):
    code = "write_busy"


class InvalidCodes(EntryError):
    code = "invalid_codes"

    def __init__(self, fields: dict[str, str]) -> None:
        super().__init__(", ".join(sorted(fields)))
        self.fields = fields


@dataclass(frozen=True, slots=True)
class UnlockInfo:
    code: str
    title: str
    emoji: str


@dataclass(frozen=True, slots=True)
class CreatedEntry:
    entry: PoopEntry
    season: Season
    stats: SeasonStats
    new_unlocks: list[UnlockInfo]
    targets: list[TargetInfo]


@contextmanager
def write_transaction(session: Session) -> Iterator[None]:
    """Commit on success, roll back on any error so the advisory locks are released at once."""
    try:
        yield
        session.commit()
    except OperationalError as exc:
        session.rollback()
        if is_lock_timeout(exc):
            raise WriteBusy from None
        raise
    except BaseException:
        session.rollback()
        raise


def begin_write(session: Session, user_id: int) -> None:
    session.execute(text(f"SET LOCAL lock_timeout = '{WRITE_LOCK_TIMEOUT}'"))
    lock_shared_for_app_write(session)
    lock_user_for_write(session, user_id)


def _tag_whitelist(cfg: SeasonConfig) -> frozenset[str] | None:
    tags = getattr(cfg, "tags", None)
    return None if tags is None else frozenset(tags)


def validate_codes(cfg: SeasonConfig, data: EntryCreate) -> None:
    bad: dict[str, str] = {}
    if data.consistency not in cfg.consistency:
        bad["consistency"] = "unknown_code"
    if data.size not in cfg.size:
        bad["size"] = "unknown_code"
    if data.shape is not None and data.shape not in cfg.shape:
        bad["shape"] = "unknown_code"
    if data.location not in cfg.location:
        bad["location"] = "unknown_code"
    whitelist = _tag_whitelist(cfg)
    if whitelist is not None:
        if any(t not in whitelist for t in data.tags):
            bad["tags"] = "unknown_tag"
    elif not all(TAG_SLUG.fullmatch(t) for t in data.tags):
        bad["tags"] = "invalid_tag"
    if bad:
        raise InvalidCodes(bad)


def _unlock_infos(cfg: SeasonConfig, codes: tuple[str, ...]) -> list[UnlockInfo]:
    defs = sorted((cfg.achievement(c) for c in codes), key=lambda a: a.sort)
    return [UnlockInfo(a.code, a.title, a.emoji) for a in defs]


def unlock_already_queued(session: Session, user_id: int, season_year: int, code: str) -> bool:
    """True if an achievement_unlocked event for (user, season, code) was ever queued.

    The kind is inlined (not a bind parameter) so the planner can match the partial index.
    """
    probe = {"user_id": user_id, "season_year": season_year, "code": code}
    return bool(
        session.scalar(
            select(
                exists().where(
                    Outbox.kind == literal(UNLOCK_EVENT, literal_execute=True),
                    Outbox.payload.contains(probe),
                )
            )
        )
    )


def _enqueue_unlocks(
    session: Session, user_id: int, season: Season, infos: list[UnlockInfo], entry_id: int | None
) -> None:
    # Delete + recreate re-earns the same unlock; announcing it again would let one user spam the
    # group. The caller holds the per-user write lock, so check-then-insert cannot race.
    for info in infos:
        if unlock_already_queued(session, user_id, season.year, info.code):
            continue
        session.add(
            Outbox(
                kind=UNLOCK_EVENT,
                payload={
                    "user_id": user_id,
                    "season_year": season.year,
                    "code": info.code,
                    "title": info.title,
                    "emoji": info.emoji,
                    "entry_id": entry_id,
                },
            )
        )


def _queue_overtakes(session: Session, entry: PoopEntry, now: dt.datetime) -> None:
    """The alerts are a courtesy: whatever goes wrong in them must not cost the user the entry."""
    try:
        with session.begin_nested():
            enqueue_overtakes(session, entry, now)
    except Exception as exc:
        logger.error("overtake alerts failed for entry %s: %s", entry.id, type(exc).__name__)


def create_entry(
    session: Session, user_id: int, data: EntryCreate, now: dt.datetime
) -> CreatedEntry:
    """Insert an entry and everything derived from it. The caller owns commit/rollback."""
    begin_write(session, user_id)
    try:
        season = current_season(session, now)
    except SeasonNotFound:
        raise SeasonClosed from None
    cfg = load_season_config(season.year)
    validate_codes(cfg, data)

    lat, lng, accuracy = data.lat, data.lng, data.accuracy

    ensure_season_catalog(session, season)
    xp = compute_xp(cfg, data.consistency, data.size, data.location, data.shape)
    entry = PoopEntry(
        user_id=user_id,
        season_id=season.id,
        occurred_at=now,
        consistency=data.consistency,
        size=data.size,
        shape=data.shape,
        location=data.location,
        note=data.note,
        note_private=data.note_private,
        tags=data.tags,
        duration_s=data.duration_s,
        lat=lat,
        lng=lng,
        accuracy=accuracy,
        xp_awarded=xp,
        weight_g=weight_of(cfg, data.size),
    )
    resolve_place(session, entry)
    session.add(entry)
    session.flush()

    result = recompute_user_season(session, user_id, season, now)
    _queue_overtakes(session, entry, now)
    infos = _unlock_infos(cfg, result.new_unlocks)

    payload: dict[str, Any] = {
        "entry_id": entry.id,
        "user_id": user_id,
        "season_year": season.year,
        "xp": xp,
        "consistency": entry.consistency,
        "size": entry.size,
        "shape": entry.shape,
        "location": entry.location,
        "occurred_at": entry.occurred_at.isoformat(),
    }
    if entry.note and not entry.note_private:
        payload["note"] = entry.note
    session.add(Outbox(kind="entry_created", payload=payload))
    _enqueue_unlocks(session, user_id, season, infos, entry.id)
    session.flush()
    unlocked = set(
        session.scalars(
            select(UserAchievement.code).where(
                UserAchievement.user_id == user_id, UserAchievement.season_id == season.id
            )
        )
    )
    targets = build_targets(cfg, trophy_progress(cfg, result.entries, unlocked), unlocked)
    return CreatedEntry(
        entry=entry, season=season, stats=result.stats, new_unlocks=infos, targets=targets
    )


def delete_entry(
    session: Session, user_id: int, entry_id: int, now: dt.datetime
) -> RecomputeResult:
    """Soft-delete one of the caller's entries. The caller owns commit/rollback."""
    begin_write(session, user_id)
    entry = session.scalar(
        select(PoopEntry)
        .where(
            PoopEntry.id == entry_id,
            PoopEntry.user_id == user_id,
            PoopEntry.deleted_at.is_(None),
        )
        .execution_options(populate_existing=True)
    )
    if entry is None:
        raise EntryNotFound
    season = session.get(Season, entry.season_id)
    assert season is not None
    if not is_writable(season, now):
        raise SeasonArchived

    ensure_season_catalog(session, season)
    entry.deleted_at = now
    entry.deleted_by = DELETED_BY_USER
    session.flush()
    result = recompute_user_season(session, user_id, season, now)
    session.add(Outbox(kind="entry_deleted", payload={"entry_id": entry_id, "user_id": user_id}))
    # Removing an entry can open a gap, which is itself an achievement condition.
    _enqueue_unlocks(
        session,
        user_id,
        season,
        _unlock_infos(load_season_config(season.year), result.new_unlocks),
        None,
    )
    session.flush()
    return result


def month_bounds(year: int, month: int) -> tuple[dt.date, dt.date]:
    """First day of the month and first day of the next one."""
    first = dt.date(year, month, 1)
    last = dt.date(year, month, calendar.monthrange(year, month)[1])
    return first, last + dt.timedelta(days=1)


def default_month(now: dt.datetime) -> int:
    return now.astimezone(ROME).month


def _month_filter(user_id: int, season: Season, month: int) -> list[Any]:
    first, next_first = month_bounds(season.year, month)
    return [
        PoopEntry.user_id == user_id,
        PoopEntry.season_id == season.id,
        PoopEntry.deleted_at.is_(None),
        PoopEntry.local_date >= first,
        PoopEntry.local_date < next_first,
    ]


def list_month(session: Session, user_id: int, season: Season, month: int) -> list[PoopEntry]:
    return list(
        session.scalars(
            select(PoopEntry)
            .where(*_month_filter(user_id, season, month))
            .order_by(PoopEntry.occurred_at.desc(), PoopEntry.id.desc())
        )
    )


def last_entry(session: Session, user_id: int, season: Season) -> PoopEntry | None:
    return session.scalar(
        select(PoopEntry)
        .where(
            PoopEntry.user_id == user_id,
            PoopEntry.season_id == season.id,
            PoopEntry.deleted_at.is_(None),
        )
        .order_by(PoopEntry.occurred_at.desc(), PoopEntry.id.desc())
        .limit(1)
    )


def month_days(
    session: Session, user_id: int, season: Season, month: int
) -> list[tuple[dt.date, int]]:
    rows = session.execute(
        select(PoopEntry.local_date, func.count())
        .where(*_month_filter(user_id, season, month))
        .group_by(PoopEntry.local_date)
        .order_by(PoopEntry.local_date)
    )
    return [(day, count) for day, count in rows]


@dataclass(slots=True)
class _Slot:
    lock: threading.Lock = field(default_factory=threading.Lock)
    users: int = 0
    done: bool = False
    fingerprint: str = ""
    value: Any = None
    expires: float = 0.0


class IdempotencyStore:
    """In-memory (user, key) -> response cache for anti double-tap.

    Per process only: with several workers a retry can land on another one and be executed twice.
    Concurrent requests with the same key wait on the first one and receive its response.
    """

    def __init__(
        self,
        ttl_s: float = 600.0,
        max_keys: int = 10_000,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._ttl = ttl_s
        self._max_keys = max_keys
        self._clock = clock
        self._slots: dict[tuple[int, str], _Slot] = {}
        self._guard = threading.Lock()

    def run(self, user_id: int, key: str, fingerprint: str, produce: Callable[[], T]) -> T:
        slot_key = (user_id, key)
        with self._guard:
            self._purge()
            slot = self._slots.get(slot_key)
            if slot is None:
                slot = self._slots[slot_key] = _Slot()
            slot.users += 1
        try:
            with slot.lock:
                if slot.done:
                    if slot.fingerprint != fingerprint:
                        raise IdempotencyKeyReused
                    return slot.value
                value = produce()
                slot.value = value
                slot.fingerprint = fingerprint
                slot.expires = self._clock() + self._ttl
                slot.done = True
                return value
        finally:
            with self._guard:
                slot.users -= 1
                if not slot.done and slot.users == 0 and self._slots.get(slot_key) is slot:
                    del self._slots[slot_key]

    def _purge(self) -> None:
        now = self._clock()
        for k in [
            k for k, s in self._slots.items() if s.done and s.users == 0 and s.expires <= now
        ]:
            del self._slots[k]
        if len(self._slots) > self._max_keys:
            for k in [k for k, s in self._slots.items() if s.done and s.users == 0]:
                del self._slots[k]
                if len(self._slots) <= self._max_keys:
                    break
