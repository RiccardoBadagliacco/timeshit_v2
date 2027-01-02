from __future__ import annotations

import datetime as dt

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.models import AppUser, Outbox, PoopEntry, ReminderPref
from app.schemas.bulletin import PeakWindowOut
from app.schemas.reminders import RemindersIn, RemindersOut
from app.services import arena
from app.services import reminder_rules as rules
from app.services.bulletin import hours_of, peak_window_of
from app.services.seasons import SeasonNotFound, current_season

# An author this close under a rival (and not before the entry) is worth an "occhio" DM.
CLOSE_GAP_G = 1000

DEFAULTS = RemindersIn(golden_hour=False, water=False, overtake=False, sunday_bulletin=False)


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
    """Queue the overtake DMs caused by `entry`.

    create_entry calls it right after the stats recompute, inside the write transaction and under
    the author's write lock, so one arena query is all it takes: the standings before the entry
    are the author's row minus the entry (weight, one entry, its xp), re-ranked in memory with the
    ordering of arena.standings, everyone else is unchanged. create_entry runs it in a savepoint:
    an error here costs the alerts, not the entry.

    A rival gets `overtake` when the author ranked below them and now ranks above, ties on kg
    included, else `overtake_close` when the author just came within CLOSE_GAP_G of kg under them.
    reminder_log keeps it to one DM per kind, rival and author per day. Rivals who switched
    overtakes off or refused DMs are never queued; inside the quiet hours the DM is held back
    until 08:00.
    """
    if entry.weight_g <= 0:
        return
    table = arena.standings(session, entry.season_id)
    author = arena.standing_of(table, entry.user_id)
    if author is None:
        return
    after = author.weight_g
    before = after - entry.weight_g
    author_after = arena.rank_key(after, author.entries, author.xp, author.user_id)
    # An author with no other entry was not in the table: behind every rival.
    author_before = (
        arena.rank_key(before, author.entries - 1, author.xp - entry.xp_awarded, author.user_id)
        if author.entries > 1
        else None
    )

    hits: list[tuple[arena.Standing, str, int]] = []
    for rival in table:
        if rival.user_id == author.user_id:
            continue
        rival_key = arena.rank_key(rival.weight_g, rival.entries, rival.xp, rival.user_id)
        if author_after < rival_key and (author_before is None or author_before > rival_key):
            hits.append((rival, rules.OVERTAKE, after - rival.weight_g))
        elif 0 < rival.weight_g - after <= CLOSE_GAP_G and not (
            0 < rival.weight_g - before <= CLOSE_GAP_G
        ):
            hits.append((rival, rules.OVERTAKE_CLOSE, rival.weight_g - after))
    if not hits:
        return

    reachable = set(
        session.scalars(
            rules.reachable_members(rules.OVERTAKE).where(
                AppUser.id.in_([rival.user_id for rival, _, _ in hits])
            )
        )
    )
    release = rules.quiet_release(now)
    due = release or now
    slot = f"{now.astimezone(rules.ROME).date().isoformat()}:{author.handle}"
    for kind in (rules.OVERTAKE, rules.OVERTAKE_CLOSE):
        wanted = {rival.user_id: (rival, gap) for rival, k, gap in hits if k == kind}
        for user_id in rules.claim(
            session, kind, slot, [uid for uid in wanted if uid in reachable]
        ):
            rival, gap = wanted[user_id]
            session.add(
                Outbox(
                    kind=kind,
                    payload={
                        "user_id": user_id,
                        "actor_user_id": author.user_id,
                        "entry_id": entry.id,
                        "slot": slot,
                        "due_at": due.isoformat(),
                        "rank": rival.rank,
                        "gap_g": gap,
                    },
                    next_attempt_at=release,
                )
            )
