import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.auth.telegram import InitDataError, InitDataErrorReason, validate_widget_data
from app.models import AppUser, WebSession
from tests.auth.helpers import (
    FAKE_TOKEN,
    ORIGIN,
    SESSION_COOKIE,
    make_init_data,
    make_settings,
    make_widget_data,
    tma,
)

DAY = 86400


def _reason(fields, **kwargs) -> InitDataErrorReason:
    with pytest.raises(InitDataError) as exc:
        validate_widget_data(fields, kwargs.pop("token", FAKE_TOKEN), max_age_s=DAY, **kwargs)
    return exc.value.reason


def test_valid_widget_data_extracts_user():
    user = validate_widget_data(make_widget_data(), FAKE_TOKEN, max_age_s=DAY)
    assert (user.id, user.username, user.first_name) == (4242, "mario", "Mario")
    assert user.photo_url == "https://t.me/i/userpic/320/mario.jpg"


def test_optional_fields_may_be_absent():
    fields = make_widget_data(user={"photo_url": None, "username": None, "last_name": "Rossi"})
    user = validate_widget_data(fields, FAKE_TOKEN, max_age_s=DAY)
    assert (user.id, user.username, user.photo_url) == (4242, None, None)


def test_tampered_field_rejected():
    fields = make_widget_data()
    fields["id"] = 1
    assert _reason(fields) is InitDataErrorReason.BAD_SIGNATURE


def test_wrong_bot_token_rejected():
    assert _reason(make_widget_data(token="999:other")) is InitDataErrorReason.BAD_SIGNATURE


def test_mini_app_webappdata_key_rejected():
    assert _reason(make_widget_data(webapp_key=True)) is InitDataErrorReason.BAD_SIGNATURE


def test_expired_and_future_rejected():
    now = time.time()
    assert _reason(make_widget_data(auth_date=int(now - DAY - 1)), now=now) is (
        InitDataErrorReason.EXPIRED
    )
    assert _reason(make_widget_data(auth_date=int(now + 120)), now=now) is (
        InitDataErrorReason.FROM_FUTURE
    )


@pytest.mark.parametrize(
    "mutate",
    [
        lambda f: f.update(extra="x"),
        lambda f: f.update(id=True),
        lambda f: f.update(first_name=None),
        lambda f: f.update(hash="nothex"),
        lambda f: f.pop("hash"),
        lambda f: f.update(username="u" * 3000),
    ],
)
def test_malformed_rejected(mutate):
    fields = make_widget_data()
    mutate(fields)
    assert _reason(fields) is InitDataErrorReason.MALFORMED


def test_non_https_photo_dropped():
    fields = make_widget_data(user={"photo_url": "javascript:alert(1)"})
    assert validate_widget_data(fields, FAKE_TOKEN, max_age_s=DAY).photo_url is None


def _post(web, fields, origin=ORIGIN):
    headers = {"Origin": origin} if origin else {}
    return web.post("/auth/telegram-widget", json=fields, headers=headers)


def _session_count(auth_session) -> int:
    return auth_session.scalar(select(func.count()).select_from(WebSession))


def test_widget_login_creates_member_session(web, auth_session, checker):
    response = _post(web, make_widget_data())
    assert response.status_code == 200
    user = auth_session.scalars(select(AppUser).where(AppUser.telegram_id == 4242)).one()
    assert response.json() == {"id": user.id, "username": "mario", "first_name": "Mario"}
    assert user.is_member is True
    assert checker.calls == [4242]
    assert _session_count(auth_session) == 1
    assert web.get("/me/whoami").json()["id"] == user.id


@pytest.mark.parametrize(
    "fields",
    [
        lambda: {**make_widget_data(), "username": "evil"},
        lambda: make_widget_data(auth_date=1_000_000),
        lambda: make_widget_data(token="999:other"),
        lambda: make_widget_data(webapp_key=True),
    ],
    ids=["tampered", "expired", "wrong_token", "webappdata_key"],
)
def test_widget_bad_signature_is_401(web, auth_session, fields):
    response = _post(web, fields())
    assert response.status_code == 401
    assert "set-cookie" not in response.headers
    assert auth_session.scalar(select(func.count()).select_from(AppUser)) == 0
    assert _session_count(auth_session) == 0


def test_widget_non_member_is_403_and_not_persisted(web, auth_session, checker):
    checker.result = False
    response = _post(web, make_widget_data())
    assert response.status_code == 403
    assert "set-cookie" not in response.headers
    assert auth_session.scalar(select(func.count()).select_from(AppUser)) == 0


@pytest.mark.parametrize("origin", [None, "https://evil.example", "null"])
def test_widget_login_requires_webapp_origin(web, auth_session, origin):
    response = _post(web, make_widget_data(), origin=origin)
    assert response.status_code == 403
    assert _session_count(auth_session) == 0


def test_login_rate_limited_per_ip_including_failures(web):
    bad = make_widget_data(token="999:other")
    statuses = [_post(web, bad).status_code for _ in range(10)]
    assert statuses == [401] * 10
    limited = _post(web, make_widget_data())
    assert limited.status_code == 429
    assert int(limited.headers["retry-after"]) >= 1
    assert web.post("/auth/magic", json={"token": "x"}, headers={"Origin": ORIGIN}).status_code == (
        429
    )


def test_relogin_revokes_previous_browser_session(web, auth_session):
    assert _post(web, make_widget_data()).status_code == 200
    first = web.cookies.get(SESSION_COOKIE)
    assert _post(web, make_widget_data()).status_code == 200
    assert web.cookies.get(SESSION_COOKIE) != first
    active = auth_session.scalar(
        select(func.count()).select_from(WebSession).where(WebSession.revoked_at.is_(None))
    )
    assert active == 1


def test_widget_payload_older_than_widget_max_age_is_401(web, auth_session):
    stale = make_widget_data(auth_date=int(time.time()) - 11 * 60)
    response = _post(web, stale)
    assert response.status_code == 401
    assert "set-cookie" not in response.headers
    assert auth_session.scalar(select(func.count()).select_from(AppUser)) == 0
    assert _session_count(auth_session) == 0


def test_widget_payload_within_widget_max_age_is_accepted(web):
    fresh = make_widget_data(auth_date=int(time.time()) - 9 * 60)
    assert _post(web, fresh).status_code == 200


def test_widget_max_age_is_configurable(build_app):
    app = build_app(make_settings(WIDGET_MAX_AGE_S=60))
    strict = TestClient(app, base_url="https://testserver")
    assert _post(strict, make_widget_data(auth_date=int(time.time()) - 120)).status_code == 401
    assert _post(strict, make_widget_data(auth_date=int(time.time()) - 30)).status_code == 200


def test_init_data_keeps_its_own_longer_max_age(client):
    old = make_init_data(auth_date=int(time.time()) - 11 * 60)
    assert client.get("/me/whoami", headers=tma(old)).status_code == 200
