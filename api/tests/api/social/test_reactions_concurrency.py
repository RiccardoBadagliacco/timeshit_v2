import datetime as dt
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.clock import get_now
from app.models import EntryReaction
from app.services import entries as svc
from tests.api.social.support import ALICE_TG, BOB_TG, NOW, Member, react, seed
from tests.api.test_entries_concurrency import _hold_global_lock
from tests.api.test_entries_support import (
    Clock,
    add_member,
    build_app,
    per_request_sessions,
    rendezvous,
)
from tests.services.dbsupport import migrated_scratch_db


@pytest.fixture
def committed_engine(engine: Engine) -> Iterator[Engine]:
    with migrated_scratch_db(engine) as eng:
        yield eng


@pytest.fixture
def impatient(monkeypatch):
    monkeypatch.setattr(svc, "WRITE_LOCK_TIMEOUT", "150ms")


def _world(engine: Engine, app) -> tuple[Member, Member, object]:
    with Session(engine) as s:
        alice_id, bob_id = add_member(s, ALICE_TG), add_member(s, BOB_TG)
        entry = seed(s, bob_id, at=NOW - dt.timedelta(hours=1))
        public_id = entry.public_id
        s.commit()
    alice = Member(TestClient(app), ALICE_TG, alice_id, "Alice")
    return alice, Member(TestClient(app), BOB_TG, bob_id, "Bob"), public_id


def _rows(engine: Engine) -> int:
    with Session(engine) as s:
        return s.scalar(select(func.count()).select_from(EntryReaction))


def test_a_double_tap_adds_one_reaction_and_both_requests_succeed(committed_engine):
    clock = Clock(NOW)
    app = build_app(per_request_sessions(committed_engine), clock)
    alice, _, public_id = _world(committed_engine, app)
    meet = rendezvous(2)

    def synced_now() -> dt.datetime:
        meet()
        return clock.now

    app.dependency_overrides[get_now] = synced_now
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(react, alice, public_id, "flush") for _ in range(2)]
        responses = [f.result() for f in futures]

    assert [r.status_code for r in responses] == [200, 200]
    assert [r.json() for r in responses][0] == responses[1].json()
    assert _rows(committed_engine) == 1


def test_racing_add_and_remove_never_error_and_leave_zero_or_one_row(committed_engine):
    clock = Clock(NOW)
    app = build_app(per_request_sessions(committed_engine), clock)
    alice, _, public_id = _world(committed_engine, app)
    meet = rendezvous(2)

    def synced_now() -> dt.datetime:
        meet()
        return clock.now

    app.dependency_overrides[get_now] = synced_now
    with ThreadPoolExecutor(max_workers=2) as pool:
        add = pool.submit(react, alice, public_id, "naso")
        remove = pool.submit(react, alice, public_id, "naso", remove=True)
        assert (add.result().status_code, remove.result().status_code) == (200, 200)
    assert _rows(committed_engine) in (0, 1)


def test_the_porting_lock_held_elsewhere_gives_503_and_nothing_is_written(
    committed_engine, impatient
):
    app = build_app(per_request_sessions(committed_engine), Clock(NOW))
    alice, _, public_id = _world(committed_engine, app)
    holder = _hold_global_lock(committed_engine)
    try:
        blocked = [react(alice, public_id, "flush"), react(alice, public_id, "flush", remove=True)]
    finally:
        holder.rollback()
        holder.close()
    for response in blocked:
        assert response.status_code == 503
        assert response.headers["retry-after"] == "5"
        assert response.json() == {"detail": "write_busy"}
    assert _rows(committed_engine) == 0
    assert react(alice, public_id, "flush").status_code == 200
    assert _rows(committed_engine) == 1
