import datetime as dt
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.clock import get_now
from app.models import AppUser, Season, WaterLog
from app.models.water import MAX_WATER_LOG_ML
from app.services import entries as svc
from app.services.water import MAX_DAILY_ML
from tests.api.test_entries_concurrency import _hold_global_lock, _hold_user_lock
from tests.api.test_entries_support import (
    UTC,
    Actor,
    Clock,
    build_app,
    per_request_sessions,
    rendezvous,
)
from tests.services.dbsupport import migrated_scratch_db

NOW = dt.datetime(2027, 3, 10, 10, 0, tzinfo=UTC)


@pytest.fixture
def committed_engine(engine: Engine) -> Iterator[Engine]:
    with migrated_scratch_db(engine) as eng:
        yield eng


@pytest.fixture
def impatient(monkeypatch):
    monkeypatch.setattr(svc, "WRITE_LOCK_TIMEOUT", "150ms")


def _drink(actor: Actor, amount: int = 250):
    return actor.client.post("/water", json={"amount_ml": amount}, headers=actor.headers)


def _total(engine: Engine) -> int:
    with Session(engine) as s:
        return s.scalar(select(func.coalesce(func.sum(WaterLog.amount_ml), 0)))


def _fill_today(engine: Engine, telegram_id: int, total_ml: int) -> None:
    with Session(engine) as s:
        user_id = s.scalars(select(AppUser.id).where(AppUser.telegram_id == telegram_id)).one()
        season_id = s.scalar(select(Season.id).where(Season.year == 2027))
        full, rest = divmod(total_ml, MAX_WATER_LOG_ML)
        for amount in [MAX_WATER_LOG_ML] * full + ([rest] if rest else []):
            s.add(WaterLog(user_id=user_id, season_id=season_id, occurred_at=NOW, amount_ml=amount))
        s.commit()


def test_two_simultaneous_drinks_cannot_jump_over_the_daily_cap(committed_engine):
    clock = Clock(NOW)
    app = build_app(per_request_sessions(committed_engine), clock)
    assert Actor(TestClient(app), 1001).get("/water/today").status_code == 200
    _fill_today(committed_engine, 1001, MAX_DAILY_ML - 1000)

    meet = rendezvous(2)

    def synced_now() -> dt.datetime:
        meet()
        return clock.now

    app.dependency_overrides[get_now] = synced_now
    actors = [Actor(TestClient(app), 1001), Actor(TestClient(app), 1001)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(_drink, a, 1000) for a in actors]
        codes = sorted(f.result().status_code for f in futures)

    assert codes == [201, 422]
    assert _total(committed_engine) == MAX_DAILY_ML


def test_global_write_lock_held_elsewhere_gives_503(committed_engine, impatient):
    actor = Actor(TestClient(build_app(per_request_sessions(committed_engine), Clock(NOW))), 1001)
    holder = _hold_global_lock(committed_engine)
    try:
        response = _drink(actor)
    finally:
        holder.rollback()
        holder.close()
    assert response.status_code == 503
    assert response.headers["retry-after"] == "5"
    assert response.json() == {"detail": "write_busy"}
    assert _total(committed_engine) == 0
    assert _drink(actor).status_code == 201


def test_user_lock_held_elsewhere_gives_503(committed_engine, impatient):
    actor = Actor(TestClient(build_app(per_request_sessions(committed_engine), Clock(NOW))), 1001)
    assert _drink(actor).status_code == 201
    with Session(committed_engine) as s:
        user_id = s.scalars(select(AppUser.id).where(AppUser.telegram_id == 1001)).one()
    holder = _hold_user_lock(committed_engine, user_id)
    try:
        response = _drink(actor)
    finally:
        holder.rollback()
        holder.close()
    assert response.status_code == 503
    assert _total(committed_engine) == 250
