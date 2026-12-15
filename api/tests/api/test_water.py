import datetime as dt
import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.db import get_session
from app.main import create_app
from app.models import Season, WaterLog
from app.routes.deps_time import get_now
from app.security.rate_limit import TokenBucketLimiter
from app.services.entries import IdempotencyStore
from app.services.water import MAX_DAILY_ML
from tests.api.test_entries_support import (
    UTC,
    Actor,
    Clock,
    add_member,
    build_app,
    shared_session_source,
)
from tests.auth.helpers import CSRF_COOKIE, ORIGIN, FakeChecker, make_settings, make_widget_data
from tests.services.dbsupport import migrated_scratch_db, rolled_back_session

ORIGIN_NOW = dt.datetime(2027, 3, 10, 10, 0, tzinfo=UTC)
TODAY_KEYS = {"consumed_ml", "goal_ml", "glasses"}


@pytest.fixture(scope="session")
def water_engine(engine: Engine) -> Iterator[Engine]:
    with migrated_scratch_db(engine) as eng:
        yield eng


@pytest.fixture
def db(water_engine: Engine) -> Iterator[Session]:
    with rolled_back_session(water_engine) as session:
        yield session


@pytest.fixture
def clock() -> Clock:
    return Clock(ORIGIN_NOW)


@pytest.fixture
def api_app(db: Session, clock: Clock):
    return build_app(shared_session_source(db), clock)


@pytest.fixture
def alice(api_app, db: Session) -> Actor:
    return Actor(TestClient(api_app), 1001, add_member(db, 1001))


@pytest.fixture
def bob(api_app, db: Session) -> Actor:
    return Actor(TestClient(api_app), 2002, add_member(db, 2002))


def drink(actor: Actor, body: dict | None = None, key: str | None = None):
    headers = actor.headers | ({"Idempotency-Key": key} if key else {})
    return actor.client.post("/water", json=body, headers=headers)


def rows(db: Session, user_id: int) -> list[WaterLog]:
    db.expire_all()
    query = select(WaterLog).where(WaterLog.user_id == user_id).order_by(WaterLog.id)
    return list(db.scalars(query))


def test_empty_day(alice):
    response = alice.get("/water/today")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {"consumed_ml": 0, "goal_ml": 2000, "glasses": 0}


def test_post_defaults_to_one_glass_and_returns_the_updated_day(alice, db):
    response = drink(alice, {})
    assert response.status_code == 201
    assert response.json() == {"consumed_ml": 250, "goal_ml": 2000, "glasses": 1}
    assert alice.get("/water/today").json() == response.json()
    (row,) = rows(db, alice.user_id)
    assert (row.amount_ml, row.occurred_at) == (250, ORIGIN_NOW)
    assert row.season_id == db.scalar(select(Season.id).where(Season.year == 2027))


def test_post_without_any_body_also_defaults(alice):
    response = alice.client.post("/water", headers=alice.headers)
    assert response.status_code == 201
    assert response.json()["consumed_ml"] == 250


def test_amounts_accumulate_and_glasses_round_down(alice):
    drink(alice, {"amount_ml": 500})
    body = drink(alice, {"amount_ml": 100}).json()
    assert set(body) == TODAY_KEYS
    assert (body["consumed_ml"], body["glasses"]) == (600, 2)
    assert drink(alice).json()["glasses"] == 3


def test_goal_can_be_exceeded(alice):
    for _ in range(9):
        body = drink(alice, {"amount_ml": 250}).json()
    assert (body["consumed_ml"], body["goal_ml"], body["glasses"]) == (2250, 2000, 9)


@pytest.mark.parametrize("amount", [1, 250, 1500])
def test_bounds_are_accepted(alice, amount):
    assert drink(alice, {"amount_ml": amount}).json()["consumed_ml"] == amount


@pytest.mark.parametrize(
    "amount", [0, -1, -250, 1501, 10**9, 2**40, "250", 250.5, True, False, None, [], {}]
)
def test_invalid_amounts_are_422_and_nothing_is_stored(alice, db, amount):
    assert drink(alice, {"amount_ml": amount}).status_code == 422
    assert rows(db, alice.user_id) == []


@pytest.mark.parametrize("body", [[], 250, "250", "null"])
def test_non_object_bodies_are_422(alice, body):
    assert drink(alice, body).status_code == 422


def test_daily_total_is_capped(alice, db):
    for _ in range(6):
        assert drink(alice, {"amount_ml": 1500}).status_code == 201
    assert drink(alice, {"amount_ml": MAX_DAILY_ML - 9000}).json()["consumed_ml"] == MAX_DAILY_ML
    over = drink(alice, {"amount_ml": 1})
    assert (over.status_code, over.json()) == (422, {"detail": "water_daily_limit"})
    assert sum(r.amount_ml for r in rows(db, alice.user_id)) == MAX_DAILY_ML


def test_cap_is_per_day_not_forever(alice, clock):
    for _ in range(6):
        drink(alice, {"amount_ml": 1500})
    drink(alice, {"amount_ml": MAX_DAILY_ML - 9000})
    assert drink(alice, {"amount_ml": 1}).status_code == 422
    clock.now += dt.timedelta(days=1)
    assert drink(alice, {"amount_ml": 250}).status_code == 201


def test_a_day_ends_at_rome_midnight(alice, clock):
    clock.now = dt.datetime(2027, 3, 10, 22, 59, tzinfo=UTC)
    drink(alice, {"amount_ml": 400})
    clock.now = dt.datetime(2027, 3, 10, 23, 0, tzinfo=UTC)
    assert alice.get("/water/today").json()["consumed_ml"] == 0
    assert drink(alice, {"amount_ml": 100}).json()["consumed_ml"] == 100
    clock.now = dt.datetime(2027, 3, 10, 12, 0, tzinfo=UTC)
    assert alice.get("/water/today").json()["consumed_ml"] == 400


def test_new_year_in_rome_belongs_to_the_new_season(alice, db, clock):
    clock.now = dt.datetime(2026, 12, 31, 23, 30, tzinfo=UTC)
    assert drink(alice, {"amount_ml": 250}).status_code == 201
    (row,) = rows(db, alice.user_id)
    assert row.season_id == db.scalar(select(Season.id).where(Season.year == 2027))
    assert row.local_date == dt.date(2027, 1, 1)


def test_users_never_see_or_touch_each_others_water(alice, bob, db):
    drink(alice, {"amount_ml": 500})
    assert bob.get("/water/today").json()["consumed_ml"] == 0
    drink(bob, {"amount_ml": 250})
    assert alice.get("/water/today").json()["consumed_ml"] == 500
    assert [r.amount_ml for r in rows(db, bob.user_id)] == [250]


def test_client_supplied_identity_and_time_are_ignored(alice, bob, db):
    body = {
        "amount_ml": 100,
        "user_id": bob.user_id,
        "telegram_id": 2002,
        "season_id": 1,
        "occurred_at": "2020-01-01T00:00:00Z",
        "local_date": "2020-01-01",
    }
    response = alice.client.post(
        f"/water?user_id={bob.user_id}",
        json=body,
        headers=alice.headers | {"X-Telegram-Id": "2002"},
    )
    assert response.status_code == 201
    assert rows(db, bob.user_id) == []
    (row,) = rows(db, alice.user_id)
    assert row.occurred_at == ORIGIN_NOW
    assert (
        alice.client.get(f"/water/today?user_id={bob.user_id}", headers=alice.headers).json()[
            "consumed_ml"
        ]
        == 100
    )


def test_no_current_season_means_409_on_write_and_404_on_read(alice, db, clock):
    clock.now = dt.datetime(2030, 6, 1, tzinfo=UTC)
    write = drink(alice, {"amount_ml": 250})
    assert (write.status_code, write.json()) == (409, {"detail": "season_closed"})
    read = alice.get("/water/today")
    assert (read.status_code, read.json()) == (404, {"detail": "season_not_found"})
    assert rows(db, alice.user_id) == []


def test_requires_authentication(api_app):
    anonymous = TestClient(api_app)
    assert anonymous.get("/water/today").status_code == 401
    assert anonymous.post("/water", json={"amount_ml": 250}).status_code == 401
    assert anonymous.post("/water", json={"amount_ml": 250}).headers["www-authenticate"] == "tma"


def test_non_members_are_403(db, clock):
    app = create_app(make_settings(), membership_checker=FakeChecker(False))
    app.dependency_overrides[get_session] = lambda: db
    app.dependency_overrides[get_now] = clock
    outsider = Actor(TestClient(app), 9999)
    assert outsider.get("/water/today").status_code == 403
    assert drink(outsider, {"amount_ml": 250}).status_code == 403
    assert db.scalar(select(func.count()).select_from(WaterLog)) == 0


def test_cookie_sessions_need_csrf_on_post(api_app, db):
    web = TestClient(api_app, base_url="https://testserver")
    login = web.post("/auth/telegram-widget", json=make_widget_data(), headers={"Origin": ORIGIN})
    assert login.status_code == 200
    assert web.get("/water/today").status_code == 200
    csrf = {"Origin": ORIGIN, "X-CSRF-Token": web.cookies.get(CSRF_COOKIE)}
    no_csrf = {"Origin": ORIGIN}
    assert web.post("/water", json={"amount_ml": 250}, headers=no_csrf).status_code == 403
    forged = {"Origin": ORIGIN, "X-CSRF-Token": "nope"}
    assert web.post("/water", json={"amount_ml": 250}, headers=forged).status_code == 403
    assert db.scalar(select(func.count()).select_from(WaterLog)) == 0
    assert web.post("/water", json={"amount_ml": 250}, headers=csrf).status_code == 201


def test_write_endpoints_are_rate_limited(api_app, alice):
    api_app.state.write_limiter = TokenBucketLimiter(capacity=2, per_seconds=3600)
    assert drink(alice).status_code == 201
    assert drink(alice).status_code == 201
    limited = drink(alice)
    assert limited.status_code == 429
    assert int(limited.headers["retry-after"]) >= 1
    assert alice.get("/water/today").status_code == 200


def test_idempotency_key_returns_same_response_without_second_write(alice, db):
    key = str(uuid.uuid4())
    first = drink(alice, {"amount_ml": 250}, key=key)
    second = drink(alice, {"amount_ml": 250}, key=key)
    assert first.status_code == second.status_code == 201
    assert first.json() == second.json() == {"consumed_ml": 250, "goal_ml": 2000, "glasses": 1}
    assert len(rows(db, alice.user_id)) == 1


def test_idempotency_keys_are_scoped_per_user_and_kept_apart_from_entries(alice, bob, db):
    key = str(uuid.uuid4())
    assert alice.post(key=key).status_code == 201
    assert drink(alice, {"amount_ml": 250}, key=key).status_code == 201
    assert drink(bob, {"amount_ml": 250}, key=key).status_code == 201
    assert len(rows(db, alice.user_id)) == len(rows(db, bob.user_id)) == 1


def test_idempotency_key_reused_with_another_body_is_422(alice, db):
    key = str(uuid.uuid4())
    drink(alice, {"amount_ml": 250}, key=key)
    response = drink(alice, {"amount_ml": 500}, key=key)
    assert (response.status_code, response.json()) == (422, {"detail": "idempotency_key_reused"})
    assert len(rows(db, alice.user_id)) == 1


def test_failed_request_does_not_consume_the_key(alice, db, clock):
    key = str(uuid.uuid4())
    clock.now = dt.datetime(2030, 6, 1, tzinfo=UTC)
    assert drink(alice, {"amount_ml": 250}, key=key).status_code == 409
    clock.now = ORIGIN_NOW
    assert drink(alice, {"amount_ml": 250}, key=key).status_code == 201
    assert len(rows(db, alice.user_id)) == 1


def test_idempotency_key_must_be_a_uuid(alice, db):
    assert drink(alice, {"amount_ml": 250}, key="not-a-uuid").status_code == 422
    assert rows(db, alice.user_id) == []


def test_idempotency_entry_expires_after_ten_minutes(alice, api_app, db):
    ticks = {"t": 1000.0}
    api_app.state.water_idempotency = IdempotencyStore(ttl_s=600, clock=lambda: ticks["t"])
    key = str(uuid.uuid4())
    drink(alice, {"amount_ml": 250}, key=key)
    ticks["t"] += 599
    drink(alice, {"amount_ml": 250}, key=key)
    assert len(rows(db, alice.user_id)) == 1
    ticks["t"] += 2
    drink(alice, {"amount_ml": 250}, key=key)
    assert len(rows(db, alice.user_id)) == 2


def undo(actor: Actor):
    return actor.client.delete("/water/last", headers=actor.headers)


def test_undo_removes_the_latest_drink_and_returns_the_day(alice, db):
    drink(alice, {"amount_ml": 250})
    drink(alice, {"amount_ml": 500})
    response = undo(alice)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {"consumed_ml": 250, "goal_ml": 2000, "glasses": 1}
    assert [r.amount_ml for r in rows(db, alice.user_id)] == [250]
    assert alice.get("/water/today").json() == response.json()


def test_undo_walks_back_one_drink_at_a_time_until_nothing_is_left(alice):
    for _ in range(3):
        drink(alice)
    assert [undo(alice).json()["glasses"] for _ in range(3)] == [2, 1, 0]
    gone = undo(alice)
    assert (gone.status_code, gone.json()) == (404, {"detail": "nothing_to_undo"})


def test_undo_picks_the_latest_by_time_not_by_insertion(alice, db, clock):
    clock.now = dt.datetime(2027, 3, 10, 12, 0, tzinfo=UTC)
    drink(alice, {"amount_ml": 300})
    clock.now = dt.datetime(2027, 3, 10, 8, 0, tzinfo=UTC)
    drink(alice, {"amount_ml": 100})
    clock.now = dt.datetime(2027, 3, 10, 15, 0, tzinfo=UTC)
    assert undo(alice).json()["consumed_ml"] == 100
    assert [r.amount_ml for r in rows(db, alice.user_id)] == [100]


def test_undo_only_touches_today_in_rome(alice, db, clock):
    clock.now = dt.datetime(2027, 3, 9, 22, 59, tzinfo=UTC)
    drink(alice, {"amount_ml": 400})
    clock.now = dt.datetime(2027, 3, 9, 23, 0, tzinfo=UTC)
    gone = undo(alice)
    assert (gone.status_code, gone.json()) == (404, {"detail": "nothing_to_undo"})
    assert [r.amount_ml for r in rows(db, alice.user_id)] == [400]


def test_undo_never_touches_another_users_drinks(alice, bob, db):
    drink(bob, {"amount_ml": 250})
    assert undo(alice).status_code == 404
    drink(alice, {"amount_ml": 500})
    assert undo(alice).json()["consumed_ml"] == 0
    assert [r.amount_ml for r in rows(db, bob.user_id)] == [250]
    assert bob.get("/water/today").json()["consumed_ml"] == 250


def test_undo_without_a_running_season_is_409(alice, db, clock):
    drink(alice, {"amount_ml": 250})
    clock.now = dt.datetime(2030, 6, 1, tzinfo=UTC)
    closed = undo(alice)
    assert (closed.status_code, closed.json()) == (409, {"detail": "season_closed"})
    assert len(rows(db, alice.user_id)) == 1


def test_undo_needs_authentication_and_csrf_and_is_rate_limited(api_app, db, alice):
    assert TestClient(api_app).delete("/water/last").status_code == 401

    web = TestClient(api_app, base_url="https://testserver")
    login = web.post("/auth/telegram-widget", json=make_widget_data(), headers={"Origin": ORIGIN})
    assert login.status_code == 200
    web.post("/water", json={"amount_ml": 250}, headers=_csrf(web))
    assert web.delete("/water/last", headers={"Origin": ORIGIN}).status_code == 403
    forged = {"Origin": ORIGIN, "X-CSRF-Token": "nope"}
    assert web.delete("/water/last", headers=forged).status_code == 403
    assert db.scalar(select(func.count()).select_from(WaterLog)) == 1
    assert web.delete("/water/last", headers=_csrf(web)).status_code == 200

    api_app.state.write_limiter = TokenBucketLimiter(capacity=1, per_seconds=3600)
    drink(alice)
    limited = undo(alice)
    assert limited.status_code == 429
    assert int(limited.headers["retry-after"]) >= 1


def _csrf(web: TestClient) -> dict[str, str]:
    return {"Origin": ORIGIN, "X-CSRF-Token": web.cookies.get(CSRF_COOKIE)}
