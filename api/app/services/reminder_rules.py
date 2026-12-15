"""Rules shared by the scheduler, the overtake alerts and the dispatcher's last-minute re-checks.

Kept apart from services.reminders (the preference routes) and free of any services.entries import:
entries calls enqueue_overtakes, so the import must not close a loop.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence
from zoneinfo import ZoneInfo

from sqlalchemy import Select, delete, false, func, select, true
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.models import AppUser, ReminderLog, ReminderPref, WaterLog

ROME = ZoneInfo("Europe/Rome")

GOLDEN_HOUR = "golden_hour"
WATER = "water"
OVERTAKE = "overtake"
OVERTAKE_CLOSE = "overtake_close"
SUNDAY_BULLETIN = "sunday_bulletin"
REMINDER_KINDS = (GOLDEN_HOUR, WATER, OVERTAKE, OVERTAKE_CLOSE, SUNDAY_BULLETIN)

# The column of reminder_pref that switches each kind, and what a missing row means.
_PREF = {
    GOLDEN_HOUR: ReminderPref.golden_hour,
    WATER: ReminderPref.water,
    OVERTAKE: ReminderPref.overtake,
    OVERTAKE_CLOSE: ReminderPref.overtake,
    SUNDAY_BULLETIN: ReminderPref.sunday_bulletin,
}
_DEFAULT = {
    GOLDEN_HOUR: true(),
    WATER: true(),
    OVERTAKE: true(),
    OVERTAKE_CLOSE: true(),
    SUNDAY_BULLETIN: false(),
}

GOLDEN_HOUR_AT = 10
WATER_HOURS = (9, 11, 13, 15, 17, 19, 21)
SUNDAY_BULLETIN_AT = 21
# The day's pace is linear from 08:00 to 21:00.
WATER_PACE_FROM = 8
WATER_PACE_SPAN = 13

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


def is_behind(drunk_ml: int, goal_ml: int, hour: int) -> bool:
    """True when `drunk_ml` is under the pace at `hour`: goal x clamp((hour - 8) / 13, 0, 1)."""
    elapsed = min(max(hour - WATER_PACE_FROM, 0), WATER_PACE_SPAN)
    return drunk_ml * WATER_PACE_SPAN < goal_ml * elapsed


def drunk_on(session: Session, user_ids: Sequence[int], day: dt.date) -> dict[int, int]:
    if not user_ids:
        return {}
    rows = session.execute(
        select(WaterLog.user_id, func.sum(WaterLog.amount_ml))
        .where(WaterLog.user_id.in_(user_ids), WaterLog.local_date == day)
        .group_by(WaterLog.user_id)
    )
    return {user_id: int(total) for user_id, total in rows}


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
