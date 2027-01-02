"""Rules shared by the scheduler, the overtake alerts and the dispatcher's last-minute re-checks.

Kept apart from services.reminders (the preference routes) and free of any services.entries import:
entries calls enqueue_overtakes, so the import must not close a loop.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence
from zoneinfo import ZoneInfo

from sqlalchemy import Select, delete, false, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.models import AppUser, ReminderLog, ReminderPref
from app.models.reminder import (
    GOLDEN_HOUR,
    OVERTAKE,
    OVERTAKE_CLOSE,
    SUNDAY_BULLETIN,
    WATER,
)
from app.services.wrapped import LOCAL_TZ

ROME = ZoneInfo(LOCAL_TZ)

# The column of reminder_pref that switches each kind, and what a missing row means.
_PREF = {
    GOLDEN_HOUR: ReminderPref.golden_hour,
    WATER: ReminderPref.water,
    OVERTAKE: ReminderPref.overtake,
    OVERTAKE_CLOSE: ReminderPref.overtake,
    SUNDAY_BULLETIN: ReminderPref.sunday_bulletin,
}
# Without a saved row every reminder is off: each user turns on the ones they want.
_DEFAULT = {
    GOLDEN_HOUR: false(),
    WATER: false(),
    OVERTAKE: false(),
    OVERTAKE_CLOSE: false(),
    SUNDAY_BULLETIN: false(),
}

GOLDEN_HOUR_AT = 10
WATER_HOURS = (9, 11, 13, 15, 17, 19, 21)
SUNDAY_BULLETIN_AT = 21

QUIET_FROM = 22
QUIET_UNTIL = 8
STALE_AFTER = dt.timedelta(hours=1)
LOG_RETENTION = dt.timedelta(days=60)


def reachable_members(kind: str) -> Select[tuple[int]]:
    """Ids of the members who may get `kind`: switch on (defaults if no row), DMs not refused."""
    return (
        select(AppUser.id)
        .outerjoin(ReminderPref, ReminderPref.user_id == AppUser.id)
        .where(
            AppUser.is_member.is_(True),
            ReminderPref.dm_blocked_at.is_(None),
            func.coalesce(_PREF[kind], _DEFAULT[kind]),
        )
    )


def may_receive(session: Session, user_id: int, kind: str) -> bool:
    return session.scalar(reachable_members(kind).where(AppUser.id == user_id)) is not None


def claim(session: Session, kind: str, slot: str, user_ids: Sequence[int]) -> list[int]:
    """Users for whom (kind, slot) was not queued yet; the PK of reminder_log makes it atomic."""
    if not user_ids:
        return []
    inserted = session.scalars(
        pg_insert(ReminderLog)
        .values([{"user_id": uid, "kind": kind, "slot": slot} for uid in user_ids])
        .on_conflict_do_nothing()
        .returning(ReminderLog.user_id)
    )
    return sorted(inserted)


def quiet_release(now: dt.datetime) -> dt.datetime | None:
    """The next 08:00 Rome when `now` falls in the quiet hours, None otherwise."""
    local = now.astimezone(ROME)
    if QUIET_UNTIL <= local.hour < QUIET_FROM:
        return None
    day = local.date() + dt.timedelta(days=1 if local.hour >= QUIET_FROM else 0)
    return dt.datetime.combine(day, dt.time(QUIET_UNTIL), tzinfo=ROME).astimezone(dt.UTC)


def rome_at(day: dt.date, hour: int) -> dt.datetime:
    return dt.datetime.combine(day, dt.time(hour), tzinfo=ROME).astimezone(dt.UTC)


def purge_log(session: Session, now: dt.datetime) -> int:
    return session.execute(
        delete(ReminderLog).where(ReminderLog.created_at < now - LOG_RETENTION)
    ).rowcount
