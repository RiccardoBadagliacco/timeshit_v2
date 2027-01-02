"""The scheduler against the porting lock, on committed data."""

import datetime as dt
from collections.abc import Callable

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app import db_locks
from app.bot import scheduler
from app.models import Outbox
from tests.bot.conftest import add_entry, add_user
from tests.reminder_support import opted_in

UTC = dt.UTC
Sessions = Callable[[], Session]
REMINDER_KINDS = ("golden_hour", "water", "sunday_bulletin")

GOLDEN = dt.datetime(2027, 3, 10, 9, 0, tzinfo=UTC)
ELEVEN = dt.datetime(2027, 3, 10, 10, 0, tzinfo=UTC)
SUNDAY = dt.datetime(2027, 3, 14, 20, 0, tzinfo=UTC)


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
    ("reminder_log_purge", GOLDEN, False, True),
]


@pytest.mark.parametrize(("job", "now", "skipped", "done"), JOBS)
def test_a_job_skips_its_run_while_porting_holds_the_lock_and_works_again_after(
    sessions, porting, loud_logs, job, now, skipped, done
):
    users = seed_players(sessions, dt.date(2027, 3, 8))
    for uid in users:
        with sessions() as session:
            session.merge(opted_in(uid, sunday_bulletin=True))
            session.commit()
    with sessions() as session:
        session.execute(text("DELETE FROM outbox"))
        session.commit()
    holder = porting(sessions)

    assert getattr(scheduler, job)(sessions, now) == skipped

    assert messages(sessions, *REMINDER_KINDS) == []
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
            session.merge(opted_in(uid, sunday_bulletin=True))
            session.commit()
    monkeypatch.setattr(scheduler.bulletin_svc, "bulletin", probe)
    scheduler.sunday_bulletin(sessions, SUNDAY)

    assert seen and all(seen)
