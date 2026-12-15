"""The scheduler against the real challenge rollover and the porting lock, on committed data."""

import datetime as dt
from collections.abc import Callable
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app import db_locks
from app.bot import scheduler
from app.models import ChallengeWeek, Outbox, ReminderPref
from app.services import challenge as challenge_svc
from tests.bot.conftest import add_entry, add_user

UTC = dt.UTC
ROME = ZoneInfo("Europe/Rome")
Sessions = Callable[[], Session]
CHALLENGE_KINDS = ("challenge_started", "challenge_closed")
REMINDER_KINDS = ("golden_hour", "water", "sunday_bulletin")

GOLDEN = dt.datetime(2027, 3, 10, 9, 0, tzinfo=UTC)
ELEVEN = dt.datetime(2027, 3, 10, 10, 0, tzinfo=UTC)
SUNDAY = dt.datetime(2027, 3, 14, 20, 0, tzinfo=UTC)


def rome(*args: int) -> dt.datetime:
    return dt.datetime(*args, tzinfo=ROME)


def seed_players(sessions: Sessions, around: dt.date) -> list[int]:
    """An early bird and a night owl with three logged days a couple of weeks before `around`."""
    early, owl = (add_user(sessions, telegram_id=300 + i) for i in range(2))
    for offset in (12, 11, 10):
        day = around - dt.timedelta(days=offset)
        add_entry(sessions, early, now=dt.datetime(day.year, day.month, day.day, 6, tzinfo=UTC))
        add_entry(sessions, owl, now=dt.datetime(day.year, day.month, day.day, 21, tzinfo=UTC))
    return [early, owl]


def messages(sessions: Sessions, *kinds: str) -> list[Outbox]:
    with sessions() as session:
        return list(
            session.scalars(select(Outbox).where(Outbox.kind.in_(kinds)).order_by(Outbox.id)).all()
        )


@pytest.fixture(autouse=True)
def clean_weeks(sessions):
    with sessions() as session:
        session.execute(text("TRUNCATE challenge_week CASCADE"))
        session.commit()


def test_new_years_day_creates_week_one_and_announces_it_at_nine_that_morning(sessions):
    seed_players(sessions, dt.date(2027, 1, 1))

    assert scheduler.challenge_rollover(sessions, rome(2027, 1, 1, 0, 5)) is True

    [started] = messages(sessions, *CHALLENGE_KINDS)
    assert started.kind == "challenge_started"
    assert started.payload["week_start"] == "2027-01-01"
    assert started.payload["week_end"] == "2027-01-03"
    assert started.next_attempt_at == rome(2027, 1, 1, 9)
    with sessions() as session:
        [week] = session.scalars(select(ChallengeWeek))
        assert (week.week_start, week.week_end, week.status) == (
            dt.date(2027, 1, 1),
            dt.date(2027, 1, 3),
            "active",
        )


def test_a_late_run_announces_at_the_next_nine_and_never_in_the_past(sessions):
    seed_players(sessions, dt.date(2027, 1, 1))
    late = rome(2027, 1, 2, 14, 0)

    scheduler.challenge_rollover(sessions, late)

    [started] = messages(sessions, *CHALLENGE_KINDS)
    assert started.next_attempt_at == rome(2027, 1, 3, 9)
    assert started.next_attempt_at > late


def test_running_every_day_over_the_new_year_announces_each_week_once_and_on_time(sessions):
    seed_players(sessions, dt.date(2026, 12, 28))
    runs = [rome(2026, 12, 28, 0, 5) + dt.timedelta(days=i) for i in range(9)]

    for run in runs:
        assert scheduler.challenge_rollover(sessions, run) is True

    sent = [
        (m.kind, m.payload["week_start"], m.next_attempt_at)
        for m in messages(sessions, *CHALLENGE_KINDS)
    ]
    assert sent == [
        ("challenge_started", "2026-12-28", rome(2026, 12, 28, 9)),
        ("challenge_closed", "2026-12-28", rome(2027, 1, 1, 9)),
        ("challenge_started", "2027-01-01", rome(2027, 1, 1, 9)),
        ("challenge_closed", "2027-01-01", rome(2027, 1, 4, 9)),
        ("challenge_started", "2027-01-04", rome(2027, 1, 4, 9)),
    ]
    with sessions() as session:
        weeks = session.scalars(select(ChallengeWeek).order_by(ChallengeWeek.week_start)).all()
        assert [(w.week_start.isoformat(), w.status) for w in weeks] == [
            ("2026-12-28", "closed"),
            ("2027-01-01", "closed"),
            ("2027-01-04", "active"),
        ]


def test_the_week_lock_is_not_held_while_the_bulletins_are_built(sessions, monkeypatch):
    early, owl = seed_players(sessions, dt.date(2027, 3, 8))
    for uid in (early, owl):
        with sessions() as session:
            session.add(ReminderPref(user_id=uid, sunday_bulletin=True))
            session.commit()
    real = scheduler.bulletin_svc.bulletin
    probes: list[tuple[int | None, bool]] = []

    def bulletin(session, user_id, season, now):
        with sessions() as probe:
            week_id = probe.scalar(select(ChallengeWeek.id))
            free = probe.scalar(
                text(
                    "SELECT pg_try_advisory_xact_lock(CAST(:ns AS integer), CAST(:week AS integer))"
                ),
                {"ns": challenge_svc.LOCK_NAMESPACE, "week": week_id or 0},
            )
        probes.append((week_id, free))
        return real(session, user_id, season, now)

    monkeypatch.setattr(scheduler.bulletin_svc, "bulletin", bulletin)

    assert scheduler.sunday_bulletin(sessions, SUNDAY) == 2

    assert len(probes) == 2
    assert all(week_id is not None and free for week_id, free in probes)
    rows = messages(sessions, "sunday_bulletin")
    assert all(r.payload["challenge"] is not None for r in rows)


@pytest.fixture
def porting(monkeypatch):
    """Holds, like the legacy porting, the exclusive lock from another transaction once asked."""
    monkeypatch.setattr(db_locks, "BEST_EFFORT_LOCK_TIMEOUT", "100ms")
    holders: list[Session] = []

    def hold(sessions: Sessions) -> Session:
        holder = sessions()
        db_locks.lock_exclusive_for_porting(holder)
        holders.append(holder)
        return holder

    yield hold
    for holder in holders:
        holder.rollback()
        holder.close()


JOBS = [
    ("golden_hour", GOLDEN, 0, 2),
    ("water", ELEVEN, 0, 2),
    ("sunday_bulletin", SUNDAY, 0, 2),
    ("challenge_rollover", GOLDEN, False, True),
]


@pytest.mark.parametrize(("job", "now", "skipped", "done"), JOBS)
def test_a_job_skips_its_run_while_porting_holds_the_lock_and_works_again_after(
    sessions, porting, loud_logs, job, now, skipped, done
):
    users = seed_players(sessions, dt.date(2027, 3, 8))
    for uid in users:
        with sessions() as session:
            session.add(ReminderPref(user_id=uid, sunday_bulletin=True))
            session.commit()
    with sessions() as session:
        session.execute(text("DELETE FROM outbox"))
        session.commit()
    holder = porting(sessions)

    assert getattr(scheduler, job)(sessions, now) == skipped

    assert messages(sessions, *REMINDER_KINDS, *CHALLENGE_KINDS) == []
    assert f"scheduler job {job} skipped: writes are paused" in loud_logs.text
    assert "Mario" not in loud_logs.text
    holder.rollback()

    assert getattr(scheduler, job)(sessions, now) == done


def test_a_job_that_runs_holds_the_shared_lock_so_porting_has_to_wait(sessions, monkeypatch):
    users = seed_players(sessions, dt.date(2027, 3, 8))
    seen: list[bool] = []

    def probe(session, user_id, season, now):
        with sessions() as other:
            other.execute(text("SET LOCAL lock_timeout = '100ms'"))
            try:
                db_locks.lock_exclusive_for_porting(other)
            except Exception:
                seen.append(True)
            else:
                seen.append(False)
        raise RuntimeError("stop")

    for uid in users:
        with sessions() as session:
            session.add(ReminderPref(user_id=uid, sunday_bulletin=True))
            session.commit()
    monkeypatch.setattr(scheduler.bulletin_svc, "bulletin", probe)
    scheduler.sunday_bulletin(sessions, SUNDAY)

    assert seen and all(seen)
