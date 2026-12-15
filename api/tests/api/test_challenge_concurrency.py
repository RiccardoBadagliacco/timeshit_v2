import datetime as dt
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select, text
from sqlalchemy.orm import Session

from app import db_locks
from app.clock import get_now
from app.models import ChallengeMember, ChallengeWeek, Outbox
from app.services import challenge as svc
from tests.api.test_entries_concurrency import _hold_global_lock
from tests.api.test_entries_support import (
    Actor,
    Clock,
    build_app,
    per_request_sessions,
    rendezvous,
)
from tests.services.challenge_support import (
    WINTER_MONDAY,
    at,
    log,
    make_member,
    season_of,
    seed_habit,
)
from tests.services.dbsupport import migrated_scratch_db

DAY = dt.timedelta(days=1)
NOW = at(WINTER_MONDAY + 2 * DAY, 12)
CALLER = 8001
NEWCOMERS = (8101, 8102)


@pytest.fixture
def committed_engine(engine: Engine) -> Iterator[Engine]:
    with migrated_scratch_db(engine) as eng:
        yield eng


def _seed_players(engine: Engine) -> int:
    """Two early birds and two night owls; returns the id of the first."""
    with Session(engine) as s:
        users = [make_member(s, CALLER + i) for i in range(4)]
        for user, hour in zip(users, (6, 7, 22, 23), strict=True):
            seed_habit(s, user, WINTER_MONDAY, hour)
        s.commit()
        return users[0].id


def _open_week(engine: Engine, user_id: int, when: dt.datetime) -> None:
    with Session(engine) as s:
        svc.current(s, user_id, season_of(s, 2027), when)
        s.commit()


def _count(engine: Engine, model) -> int:
    with Session(engine) as s:
        return s.scalar(select(func.count()).select_from(model))


def _read_together(engine: Engine, telegram_ids: tuple[int, ...]):
    clock = Clock(NOW)
    app = build_app(per_request_sessions(engine), clock)
    meet = rendezvous(len(telegram_ids))

    def synced_now() -> dt.datetime:
        meet()
        return clock.now

    app.dependency_overrides[get_now] = synced_now
    actors = [Actor(TestClient(app), tg) for tg in telegram_ids]
    with ThreadPoolExecutor(max_workers=len(actors)) as pool:
        futures = [pool.submit(a.get, "/challenge") for a in actors]
        return [f.result() for f in futures]


def test_two_first_reads_create_one_week_and_one_roster(committed_engine):
    _seed_players(committed_engine)

    first, second = _read_together(committed_engine, (CALLER, CALLER + 2))

    assert (first.status_code, second.status_code) == (200, 200)
    assert first.json()["week_start"] == "2027-02-01"
    assert [t["size"] for t in first.json()["teams"]] == [2, 2]
    assert first.json()["teams"] == [{**t, "mine": not t["mine"]} for t in second.json()["teams"]]
    assert _count(committed_engine, ChallengeWeek) == 1
    assert _count(committed_engine, ChallengeMember) == 4


def test_two_newcomers_reading_together_end_up_balanced_once_both_have_been_synced(
    committed_engine,
):
    first_id = _seed_players(committed_engine)
    _open_week(committed_engine, first_id, at(WINTER_MONDAY, 0, 5))
    with Session(committed_engine) as s:
        for telegram_id in NEWCOMERS:
            log(s, make_member(s, telegram_id), at(WINTER_MONDAY + DAY, 9))
        s.commit()

    responses = _read_together(committed_engine, NEWCOMERS)

    # A reader that finds the week lock busy shows the roster as stored and leaves the sync to
    # the next read, so what each one sees mid-race may still miss the other newcomer.
    assert [r.status_code for r in responses] == [200, 200]
    for response in responses:
        sizes = [t["size"] for t in response.json()["teams"]]
        assert 4 <= sum(sizes) <= 6 and abs(sizes[0] - sizes[1]) <= 1
    follow_up = [
        Actor(TestClient(_app(committed_engine)), tg).get("/challenge") for tg in NEWCOMERS
    ]
    for response in follow_up:
        assert [t["size"] for t in response.json()["teams"]] == [3, 3]
    assert sorted(t["mine"] for r in follow_up for t in r.json()["teams"]) == [
        False,
        False,
        True,
        True,
    ]
    assert _count(committed_engine, ChallengeWeek) == 1
    assert _count(committed_engine, ChallengeMember) == 6


@pytest.fixture
def impatient(monkeypatch):
    monkeypatch.setattr(db_locks, "BEST_EFFORT_LOCK_TIMEOUT", "150ms")


def _app(engine: Engine):
    return build_app(per_request_sessions(engine), Clock(NOW))


def test_a_read_while_porting_holds_the_lock_shows_the_stored_week_and_writes_nothing(
    committed_engine, impatient
):
    first_id = _seed_players(committed_engine)
    _open_week(committed_engine, first_id, NOW)
    with Session(committed_engine) as s:
        log(s, make_member(s, NEWCOMERS[0]), at(WINTER_MONDAY + DAY, 9))
        s.commit()
    holder = _hold_global_lock(committed_engine)
    try:
        newcomer = Actor(TestClient(_app(committed_engine)), NEWCOMERS[0]).get("/challenge")
        regular = Actor(TestClient(_app(committed_engine)), CALLER).get("/challenge")
    finally:
        holder.rollback()
        holder.close()

    assert (newcomer.status_code, regular.status_code) == (200, 200)
    assert [t["size"] for t in newcomer.json()["teams"]] == [2, 2]
    assert not any(t["mine"] for t in newcomer.json()["teams"])
    assert any(t["mine"] for t in regular.json()["teams"])
    assert _count(committed_engine, ChallengeMember) == 4

    healed = Actor(TestClient(_app(committed_engine)), NEWCOMERS[0]).get("/challenge")
    assert sum(t["size"] for t in healed.json()["teams"]) == 5
    assert _count(committed_engine, ChallengeMember) == 5


def test_a_first_read_while_porting_holds_the_lock_creates_nothing(committed_engine, impatient):
    _seed_players(committed_engine)
    holder = _hold_global_lock(committed_engine)
    try:
        response = Actor(TestClient(_app(committed_engine)), CALLER).get("/challenge")
    finally:
        holder.rollback()
        holder.close()

    assert (response.status_code, response.json()) == (200, None)
    assert _count(committed_engine, ChallengeWeek) == 0


def test_a_reader_does_not_wait_for_a_busy_week_lock(committed_engine):
    first_id = _seed_players(committed_engine)
    _open_week(committed_engine, first_id, NOW)
    with Session(committed_engine) as s:
        log(s, make_member(s, NEWCOMERS[0]), at(WINTER_MONDAY + DAY, 9))
        week_id = s.scalar(select(ChallengeWeek.id))
        s.commit()
    holder = committed_engine.connect()
    holder.execute(
        text("SELECT pg_advisory_xact_lock(CAST(:ns AS integer), CAST(:week AS integer))"),
        {"ns": svc.LOCK_NAMESPACE, "week": week_id},
    )
    try:
        started = time.monotonic()
        response = Actor(TestClient(_app(committed_engine)), NEWCOMERS[0]).get("/challenge")
        elapsed = time.monotonic() - started
    finally:
        holder.rollback()
        holder.close()

    assert response.status_code == 200
    assert [t["size"] for t in response.json()["teams"]] == [2, 2]
    assert elapsed < 5
    assert _count(committed_engine, ChallengeMember) == 4


def test_two_schedulers_rolling_over_together_queue_two_messages(committed_engine):
    first_id = _seed_players(committed_engine)
    _open_week(committed_engine, first_id, NOW)
    meet = rendezvous(2)
    monday = at(WINTER_MONDAY + 7 * DAY, 0, 5)

    def tick() -> None:
        with Session(committed_engine) as s:
            meet()
            svc.rollover(s, monday)
            s.commit()

    with ThreadPoolExecutor(max_workers=2) as pool:
        for future in [pool.submit(tick) for _ in range(2)]:
            future.result()

    with Session(committed_engine) as s:
        assert sorted(s.scalars(select(Outbox.kind))) == ["challenge_closed", "challenge_started"]
        assert sorted(s.scalars(select(ChallengeWeek.status))) == ["active", "closed"]
