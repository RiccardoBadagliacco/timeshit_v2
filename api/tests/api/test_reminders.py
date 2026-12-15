from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.models import ReminderPref
from app.security.rate_limit import TokenBucketLimiter
from tests.api.bulletin_support import at, log
from tests.api.conftest import JAN_2_2027
from tests.auth.helpers import CSRF_COOKIE, ORIGIN, make_widget_data

DEFAULTS = {"golden_hour": True, "water": True, "overtake": True, "sunday_bulletin": False}
CHANGED = {"golden_hour": False, "water": True, "overtake": False, "sunday_bulletin": True}
MARCH_2027 = at(2027, 3, 10, 12, 0)


@pytest.fixture
def me(make_user):
    return make_user(4242, username="mario", first_name="Mario")


@pytest.fixture
def other(make_user):
    return make_user(5151, username="luigi", first_name="Luigi")


@pytest.fixture
def get(client, auth):
    def fetch(telegram_id: int = 4242):
        return client.get("/reminders", headers=auth(telegram_id))

    return fetch


@pytest.fixture
def put(client, auth):
    def send(body, telegram_id: int = 4242):
        return client.put("/reminders", json=body, headers=auth(telegram_id))

    return send


def rows(session) -> list[ReminderPref]:
    session.expire_all()
    return list(session.scalars(select(ReminderPref).order_by(ReminderPref.user_id)))


def test_a_user_without_a_row_gets_the_defaults(get, me, migrated_session):
    response = get()
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {
        **DEFAULTS,
        "dm_status": "ok",
        "peak_window": None,
        "active_season_live": True,
    }
    assert rows(migrated_session) == []


def test_put_stores_the_switches_and_get_returns_them(get, put, me, migrated_session, clock):
    response = put(CHANGED)
    assert response.status_code == 200
    expected = {**CHANGED, "dm_status": "ok", "peak_window": None, "active_season_live": True}
    assert response.json() == expected
    assert get().json() == expected
    (row,) = rows(migrated_session)
    assert (row.user_id, row.updated_at, row.dm_blocked_at) == (me.id, clock.now, None)


def test_put_replaces_the_previous_switches_in_place(put, get, me, migrated_session, clock):
    put(CHANGED)
    clock.now = datetime(2026, 12, 15, 8, 0, tzinfo=UTC)
    assert put(DEFAULTS).json()["sunday_bulletin"] is False
    (row,) = rows(migrated_session)
    assert (row.golden_hour, row.water, row.overtake, row.sunday_bulletin) == (
        True,
        True,
        True,
        False,
    )
    assert row.updated_at == clock.now
    assert {k: get().json()[k] for k in DEFAULTS} == DEFAULTS


def test_every_switch_can_be_turned_off(put, me):
    off = dict.fromkeys(DEFAULTS, False)
    assert {k: put(off).json()[k] for k in DEFAULTS} == off


@pytest.mark.parametrize(
    "patch",
    [
        {"water": "yes"},
        {"water": "true"},
        {"water": 1},
        {"water": 0},
        {"water": None},
        {"golden_hour": []},
        {"overtake": {}},
        {"sunday_bulletin": 1.0},
    ],
)
def test_switches_must_be_real_booleans(put, me, migrated_session, patch):
    assert put({**DEFAULTS, **patch}).status_code == 422
    assert rows(migrated_session) == []


@pytest.mark.parametrize("missing", list(DEFAULTS))
def test_all_four_switches_are_required(put, me, migrated_session, missing):
    body = {k: v for k, v in DEFAULTS.items() if k != missing}
    assert put(body).status_code == 422
    assert put({}).status_code == 422
    assert rows(migrated_session) == []


def test_a_blocked_dm_shows_up_and_survives_a_save(get, put, me, migrated_session, clock):
    migrated_session.add(ReminderPref(user_id=me.id, dm_blocked_at=clock.now))
    migrated_session.flush()
    body = get().json()
    assert (body["dm_status"], {k: body[k] for k in DEFAULTS}) == ("blocked", DEFAULTS)

    saved = put(CHANGED)
    assert (saved.json()["dm_status"], saved.json()["water"]) == ("blocked", True)
    (row,) = rows(migrated_session)
    assert row.dm_blocked_at == clock.now
    assert get().json()["dm_status"] == "blocked"


def test_preferences_belong_to_the_caller(get, put, me, other, migrated_session):
    put(CHANGED)
    assert {k: get(5151).json()[k] for k in DEFAULTS} == DEFAULTS
    put(dict.fromkeys(DEFAULTS, False), 5151)
    assert {k: get().json()[k] for k in DEFAULTS} == CHANGED
    assert [(r.user_id, r.golden_hour) for r in rows(migrated_session)] == [
        (me.id, False),
        (other.id, False),
    ]


def test_the_peak_window_uses_only_my_entries_of_the_running_season(
    get, me, other, migrated_session, clock
):
    clock.now = MARCH_2027
    for day in (1, 2, 3):
        log(migrated_session, me, at(2026, 6, day, 7, 0))
    for when in (at(2027, 3, 1, 19, 10), at(2027, 3, 2, 19, 40), at(2027, 3, 3, 20, 5)):
        log(migrated_session, me, when)
    log(migrated_session, me, at(2027, 3, 4, 7, 0))
    log(migrated_session, me, at(2027, 3, 5, 3, 0), deleted=True)
    for day in range(1, 10):
        log(migrated_session, other, at(2027, 3, day, 3, 0))
    body = get().json()
    assert body["peak_window"] == {"start_hour": 19, "end_hour": 21, "pct": 75}
    assert body["active_season_live"] is True
    assert get(5151).json()["peak_window"] == {"start_hour": 2, "end_hour": 4, "pct": 100}


def test_with_no_running_season_the_switches_still_work(get, put, me, migrated_session, clock):
    log(migrated_session, me, at(2027, 3, 1, 19, 10))
    clock.now = datetime(2028, 3, 1, 12, 0, tzinfo=UTC)
    body = get().json()
    assert (body["active_season_live"], body["peak_window"]) == (False, None)
    saved = put(CHANGED)
    assert saved.status_code == 200
    assert (saved.json()["active_season_live"], saved.json()["golden_hour"]) == (False, False)
    assert rows(migrated_session)[0].golden_hour is False


def test_the_new_year_moves_the_window_to_the_new_season(get, me, migrated_session, clock):
    log(migrated_session, me, at(2026, 12, 20, 8, 0))
    assert get().json()["peak_window"] == {"start_hour": 7, "end_hour": 9, "pct": 100}
    clock.now = JAN_2_2027
    body = get().json()
    assert (body["peak_window"], body["active_season_live"]) == (None, True)


def test_cookie_sessions_need_csrf_on_put(client, migrated_session):
    web = TestClient(client.app, base_url="https://testserver")
    login = web.post("/auth/telegram-widget", json=make_widget_data(), headers={"Origin": ORIGIN})
    assert login.status_code == 200
    assert web.get("/reminders").status_code == 200
    for headers in ({"Origin": ORIGIN}, {"Origin": ORIGIN, "X-CSRF-Token": "nope"}):
        assert web.put("/reminders", json=CHANGED, headers=headers).status_code == 403
    assert rows(migrated_session) == []
    csrf = {"Origin": ORIGIN, "X-CSRF-Token": web.cookies.get(CSRF_COOKIE)}
    assert web.put("/reminders", json=CHANGED, headers=csrf).status_code == 200
    assert len(rows(migrated_session)) == 1


def test_put_is_rate_limited(client, put, me):
    client.app.state.write_limiter = TokenBucketLimiter(capacity=1, per_seconds=3600)
    assert put(CHANGED).status_code == 200
    limited = put(DEFAULTS)
    assert limited.status_code == 429
    assert int(limited.headers["retry-after"]) >= 1


def test_put_takes_the_write_locks(put, me, sql_log):
    put(CHANGED)
    locks = [s for s, _ in sql_log if "pg_advisory_xact_lock" in s]
    assert len(locks) == 2


def test_the_row_count_never_grows_past_one_per_user(put, me, migrated_session):
    for _ in range(3):
        put(CHANGED)
    assert migrated_session.scalar(select(func.count()).select_from(ReminderPref)) == 1
