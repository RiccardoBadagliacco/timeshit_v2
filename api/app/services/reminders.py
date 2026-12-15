from __future__ import annotations

import datetime as dt

from sqlalchemy.orm import Session

from app.models import PoopEntry
from app.schemas.reminders import RemindersIn, RemindersOut


def get_prefs(session: Session, user_id: int, now: dt.datetime) -> RemindersOut:
    """The caller's switches; a missing reminder_pref row means the defaults."""
    raise NotImplementedError


def set_prefs(session: Session, user_id: int, data: RemindersIn, now: dt.datetime) -> RemindersOut:
    """Upsert the four switches and return the same shape as get_prefs. Caller owns the commit."""
    raise NotImplementedError


def enqueue_overtakes(session: Session, entry: PoopEntry, now: dt.datetime) -> None:
    """Queue the overtake DMs caused by `entry`. No-op until the bot unit fills it in.

    create_entry calls it right after the stats recompute, inside the write transaction and under
    the author's write lock. It takes no before/after standings on purpose: capturing them in
    create_entry costs two extra arena queries on every write even while this is a no-op. The
    implementation reads the standings after the recompute and derives the before ones by taking
    the entry back out of the author's row (weight_g, one entry, xp_awarded).
    """
