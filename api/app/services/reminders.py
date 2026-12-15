from __future__ import annotations

import datetime as dt

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.models import PoopEntry, ReminderPref
from app.schemas.bulletin import PeakWindowOut
from app.schemas.reminders import RemindersIn, RemindersOut
from app.services.bulletin import hours_of, peak_window_of
from app.services.seasons import SeasonNotFound, current_season

DEFAULTS = RemindersIn(golden_hour=True, water=True, overtake=True, sunday_bulletin=False)


def _present(
    session: Session, user_id: int, switches: RemindersIn, blocked: bool, now: dt.datetime
) -> RemindersOut:
    peak: PeakWindowOut | None = None
    try:
        season = current_season(session, now)
    except SeasonNotFound:
        live = False
    else:
        live = True
        peak = peak_window_of(hours_of(session, season.id, user_id))
    return RemindersOut(
        **switches.model_dump(),
        dm_status="blocked" if blocked else "ok",
        peak_window=peak,
        active_season_live=live,
    )


def get_prefs(session: Session, user_id: int, now: dt.datetime) -> RemindersOut:
    """The caller's switches; a missing reminder_pref row means the defaults."""
    row = session.execute(
        select(
            ReminderPref.golden_hour,
            ReminderPref.water,
            ReminderPref.overtake,
            ReminderPref.sunday_bulletin,
            ReminderPref.dm_blocked_at,
        ).where(ReminderPref.user_id == user_id)
    ).one_or_none()
    if row is None:
        return _present(session, user_id, DEFAULTS, False, now)
    switches = RemindersIn(
        golden_hour=row.golden_hour,
        water=row.water,
        overtake=row.overtake,
        sunday_bulletin=row.sunday_bulletin,
    )
    return _present(session, user_id, switches, row.dm_blocked_at is not None, now)


def set_prefs(session: Session, user_id: int, data: RemindersIn, now: dt.datetime) -> RemindersOut:
    """Upsert the four switches and return the same shape as get_prefs. Caller owns the commit."""
    values = data.model_dump()
    blocked_at = session.execute(
        pg_insert(ReminderPref)
        .values(user_id=user_id, updated_at=now, **values)
        .on_conflict_do_update(
            index_elements=[ReminderPref.user_id], set_={**values, "updated_at": now}
        )
        .returning(ReminderPref.dm_blocked_at)
    ).scalar_one()
    return _present(session, user_id, data, blocked_at is not None, now)


def enqueue_overtakes(session: Session, entry: PoopEntry, now: dt.datetime) -> None:
    """Queue the overtake DMs caused by `entry`. No-op until the bot unit fills it in.

    create_entry calls it right after the stats recompute, inside the write transaction and under
    the author's write lock. It takes no before/after standings on purpose: capturing them in
    create_entry costs two extra arena queries on every write even while this is a no-op. The
    implementation reads the standings after the recompute and derives the before ones by taking
    the entry back out of the author's row (weight_g, one entry, xp_awarded).
    """
