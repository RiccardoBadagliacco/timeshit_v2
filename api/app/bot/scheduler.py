"""Clock-driven reminders and the weekly challenge rollover.

Every job runs in its own transaction, in a worker thread, and never talks to Telegram: it only
queues outbox rows for the dispatcher. Two layers keep a tick from queueing twice, whichever
process runs it: pg_try_advisory_xact_lock lets one run at a time (the other skips), and the
primary key of reminder_log lets a user get a given (kind, slot) only once. A row is queued only
when the log insert actually inserted. A job also takes the shared app-write lock, so it skips its
run while the legacy porting holds the exclusive one.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import exists, text
from sqlalchemy.orm import Session

from app.db_locks import try_lock_shared_for_app_write
from app.gamification import load_season_config
from app.models import AppUser, Outbox, PoopEntry, Season
from app.schemas.challenge import ChallengeOut
from app.services import bulletin as bulletin_svc
from app.services import challenge as challenge_svc
from app.services import reminder_rules as rules
from app.services.seasons import SeasonNotFound, current_season

logger = logging.getLogger(__name__)

# First int4 of the two-key advisory lock; the second one is hashtext(job name).
SCHED_KEY = 0x53434845
MISFIRE_GRACE_S = 900

Sessions = Callable[[], Session]


def _now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


@contextmanager
def _job(sessions: Sessions, name: str) -> Iterator[Session | None]:
    """A transaction that holds the job's advisory lock; None when another run holds it.

    None too when porting holds the exclusive app-write lock: the next tick does the work.
    """
    with sessions() as session:
        locked = session.scalar(
            text("SELECT pg_try_advisory_xact_lock(CAST(:key AS integer), hashtext(:job))"),
            {"key": SCHED_KEY, "job": name},
        )
        if not locked:
            logger.info("scheduler job %s skipped: another run holds it", name)
            session.rollback()
            yield None
            return
        if not try_lock_shared_for_app_write(session):
            logger.info("scheduler job %s skipped: writes are paused", name)
            session.rollback()
            yield None
            return
        yield session
        session.commit()


def _live_season(session: Session, now: dt.datetime) -> Season | None:
    try:
        return current_season(session, now)
    except SeasonNotFound:
        return None


def _enqueue(
    session: Session,
    kind: str,
    slot: str,
    due: dt.datetime,
    user_ids: list[int],
    extra: Callable[[int], dict[str, Any]] = lambda _uid: {},
) -> int:
    queued = rules.claim(session, kind, slot, user_ids)
    for user_id in queued:
        payload = {"user_id": user_id, "slot": slot, "due_at": due.isoformat(), **extra(user_id)}
        session.add(Outbox(kind=kind, payload=payload))
    logger.info("scheduler %s slot queued for %s of %s users", kind, len(queued), len(user_ids))
    return len(queued)


def golden_hour(sessions: Sessions, now: dt.datetime | None = None) -> int:
    """10:00: a nudge for whoever has no log yet today. Returns how many DMs were queued."""
    now = now or _now()
    today = now.astimezone(rules.ROME).date()
    with _job(sessions, rules.GOLDEN_HOUR) as session:
        if session is None:
            return 0
        season = _live_season(session, now)
        if season is None:
            return 0
        logged_today = exists().where(
            PoopEntry.user_id == AppUser.id,
            PoopEntry.season_id == season.id,
            PoopEntry.local_date == today,
            PoopEntry.deleted_at.is_(None),
        )
        ids = list(session.scalars(rules.reachable_members(rules.GOLDEN_HOUR).where(~logged_today)))
        return _enqueue(
            session,
            rules.GOLDEN_HOUR,
            today.isoformat(),
            rules.rome_at(today, rules.GOLDEN_HOUR_AT),
            ids,
        )


def water(sessions: Sessions, now: dt.datetime | None = None) -> int:
    """At the water slots: a nudge for whoever is under the day's pace. Returns the DMs queued."""
    now = now or _now()
    local = now.astimezone(rules.ROME)
    hour = local.hour
    if hour not in rules.WATER_HOURS:
        return 0
    with _job(sessions, rules.WATER) as session:
        if session is None:
            return 0
        season = _live_season(session, now)
        if season is None:
            return 0
        goal = load_season_config(season.year).water_goal_ml
        ids = list(session.scalars(rules.reachable_members(rules.WATER)))
        drunk = rules.drunk_on(session, ids, local.date())
        behind = [uid for uid in ids if rules.is_behind(drunk.get(uid, 0), goal, hour)]
        return _enqueue(
            session,
            rules.WATER,
            f"{local.date().isoformat()}T{hour:02d}",
            rules.rome_at(local.date(), hour),
            behind,
            lambda _uid: {"goal_ml": goal},
        )


def _challenge_line(out: ChallengeOut | None) -> dict[str, Any] | None:
    if out is None:
        return None
    first, second = out.teams
    lead, trail = (first, second) if first.score >= second.score else (second, first)
    return {
        "team": None if first.score == second.score else lead.name,
        "lead": lead.score,
        "trail": trail.score,
    }


def _week_line(
    sessions: Sessions, user_id: int, season: Season, now: dt.datetime
) -> dict[str, Any] | None:
    """The challenge line, read in a transaction of its own.

    Reading the week may enrol players and so takes the week lock; that lock must end with this
    short transaction, not with the job that is about to loop over every user.
    """
    try:
        with sessions() as session:
            writable = try_lock_shared_for_app_write(session)
            line = _challenge_line(
                challenge_svc.current(session, user_id, season, now, writable=writable)
            )
            session.commit()
            return line
    except Exception as exc:
        logger.error("scheduler sunday_bulletin challenge line failed: %s", type(exc).__name__)
        return None


def sunday_bulletin(sessions: Sessions, now: dt.datetime | None = None) -> int:
    """Sunday 21:00: the week in one message, for whoever opted in. Returns the DMs queued."""
    now = now or _now()
    local = now.astimezone(rules.ROME)
    monday = local.date() - dt.timedelta(days=local.weekday())
    slot = monday.isoformat()
    with _job(sessions, rules.SUNDAY_BULLETIN) as session:
        if session is None:
            return 0
        season = _live_season(session, now)
        if season is None:
            return 0
        queued = 0
        user_ids = session.scalars(rules.reachable_members(rules.SUNDAY_BULLETIN)).all()
        challenge = _week_line(sessions, user_ids[0], season, now) if user_ids else None
        for user_id in user_ids:
            # One user's failure must not cost the others their bulletin: the savepoint takes the
            # claim back with it, so that user is simply tried again by the next run.
            try:
                with session.begin_nested():
                    if not rules.claim(session, rules.SUNDAY_BULLETIN, slot, [user_id]):
                        continue
                    report = bulletin_svc.bulletin(session, user_id, season, now)
                    session.add(
                        Outbox(
                            kind=rules.SUNDAY_BULLETIN,
                            payload={
                                "user_id": user_id,
                                "slot": slot,
                                "due_at": rules.rome_at(
                                    local.date(), rules.SUNDAY_BULLETIN_AT
                                ).isoformat(),
                                "week_from": report.regularity.week_from.isoformat(),
                                "week_to": report.regularity.week_to.isoformat(),
                                "entries": report.regularity.entries,
                                "active_days": report.regularity.active_days,
                                "score": report.regularity.score,
                                "peak_hour": report.peak_hour,
                                "challenge": challenge,
                            },
                        )
                    )
                    queued += 1
            except Exception as exc:
                logger.error("scheduler sunday_bulletin failed for a user: %s", type(exc).__name__)
        logger.info("scheduler sunday_bulletin queued %s", queued)
        return queued


def challenge_rollover(sessions: Sessions, now: dt.datetime | None = None) -> bool:
    """Every day at 00:05: close the finished weeks, open the current one, trim the reminder log.

    Daily, not weekly: a week that starts in the middle of the week (1 January) is opened the day
    it starts, and a missed run is made up for the next day. Idempotent.
    """
    now = now or _now()
    with _job(sessions, "challenge_rollover") as session:
        if session is None:
            return False
        challenge_svc.rollover(session, now)
        purged = rules.purge_log(session, now)
        logger.info("scheduler challenge_rollover done, %s old reminder_log rows removed", purged)
        return True


@dataclass(frozen=True, slots=True)
class JobSpec:
    id: str
    func: Callable[..., Any]
    cron: dict[str, Any]
    at_start: bool = False


JOBS = (
    JobSpec("golden_hour", golden_hour, {"hour": rules.GOLDEN_HOUR_AT, "minute": 0}),
    JobSpec("water", water, {"hour": ",".join(str(h) for h in rules.WATER_HOURS), "minute": 0}),
    JobSpec(
        "sunday_bulletin",
        sunday_bulletin,
        {"day_of_week": "sun", "hour": rules.SUNDAY_BULLETIN_AT, "minute": 0},
    ),
    JobSpec("challenge_rollover", challenge_rollover, {"hour": 0, "minute": 5}, at_start=True),
)


def _runner(spec: JobSpec, sessions: Sessions) -> Callable[[], Any]:
    async def run() -> None:
        try:
            await asyncio.to_thread(spec.func, sessions)
        except Exception as exc:
            logger.error("scheduler job %s failed: %s", spec.id, type(exc).__name__)

    return run


def build_scheduler(sessions: Sessions) -> AsyncIOScheduler:
    """The jobs registered, not started: the caller starts it inside its running event loop."""
    scheduler = AsyncIOScheduler(
        timezone=rules.ROME,
        job_defaults={"coalesce": True, "misfire_grace_time": MISFIRE_GRACE_S, "max_instances": 1},
    )
    for spec in JOBS:
        scheduler.add_job(
            _runner(spec, sessions),
            CronTrigger(timezone=rules.ROME, **spec.cron),
            id=spec.id,
            name=spec.id,
            # A restart in the middle of the day must not leave the week open until tomorrow.
            **({"next_run_time": _now()} if spec.at_start else {}),
        )
    return scheduler
