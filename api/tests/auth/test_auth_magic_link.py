import logging
from datetime import timedelta
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update

from app.auth.magic import LOGIN_LIMIT, LOGIN_WINDOW
from app.bot import service
from app.models import AppUser, LoginToken
from tests.auth.helpers import (
    CSRF_COOKIE,
    ORIGIN,
    make_init_data,
    make_settings,
    make_widget_data,
    tma,
)

PATH = "/auth/magic-link"


@pytest.fixture
def member(auth_session) -> AppUser:
    user = AppUser(telegram_id=4242, username="mario", first_name="Mario", is_member=True)
    auth_session.add(user)
    auth_session.commit()
    return user


@pytest.fixture
def loud_logs(monkeypatch, caplog):
    for name in list(logging.root.manager.loggerDict):
        monkeypatch.setattr(logging.getLogger(name), "disabled", False)
    caplog.set_level(logging.DEBUG)
    return caplog


def _login(web) -> None:
    response = web.post(
        "/auth/telegram-widget", json=make_widget_data(), headers={"Origin": ORIGIN}
    )
    assert response.status_code == 200


def _csrf(web) -> dict[str, str]:
    return {"Origin": ORIGIN, "X-CSRF-Token": web.cookies.get(CSRF_COOKIE)}


def _fragment(url: str) -> dict[str, list[str]]:
    return parse_qs(urlsplit(url).fragment)


def _token(url: str) -> str:
    return _fragment(url)["t"][0]


def _consume(web, token: str):
    return web.post("/auth/magic", json={"token": token}, headers={"Origin": ORIGIN})


def _count(auth_session) -> int:
    return auth_session.scalar(select(func.count()).select_from(LoginToken))


def test_requires_authentication(web, auth_session):
    assert web.post(PATH).status_code == 401
    assert _count(auth_session) == 0


def test_cookie_session_needs_csrf(web, auth_session):
    _login(web)
    assert web.post(PATH, headers={"Origin": ORIGIN}).status_code == 403
    wrong = {"Origin": ORIGIN, "X-CSRF-Token": "nope"}
    assert web.post(PATH, headers=wrong).status_code == 403
    assert web.post(PATH, headers={"X-CSRF-Token": web.cookies.get(CSRF_COOKIE)}).status_code == 403
    assert _count(auth_session) == 0
    assert web.post(PATH, headers=_csrf(web)).status_code == 200


def test_mini_app_needs_no_csrf(web):
    assert web.post(PATH, headers=tma(make_init_data())).status_code == 200


def test_outsiders_get_nothing(web, auth_session, checker):
    checker.result = False
    assert web.post(PATH, headers=tma(make_init_data())).status_code == 403
    assert _count(auth_session) == 0


def test_the_token_rides_the_fragment_and_names_only_the_install_destination(web):
    url = web.post(PATH, headers=tma(make_init_data())).json()["url"]
    parts = urlsplit(url)
    assert f"{parts.scheme}://{parts.netloc}" == ORIGIN
    assert parts.path == "/auth/magic/"
    assert parts.query == ""
    assert _token(url) not in url.split("#")[0]
    assert sorted(_fragment(url)) == ["next", "t"]
    assert _fragment(url)["next"] == ["install"]


def test_the_link_logs_in_once(web, auth_session):
    url = web.post(PATH, headers=tma(make_init_data())).json()["url"]
    browser = TestClient(web.app, base_url="https://testserver")
    response = _consume(browser, _token(url))
    assert response.status_code == 200
    assert browser.get("/me/whoami").status_code == 200
    browser.cookies.clear()
    assert _consume(browser, _token(url)).status_code == 401


def test_the_link_expires_after_five_minutes(web, auth_session):
    url = web.post(PATH, headers=tma(make_init_data())).json()["url"]
    row = auth_session.scalars(select(LoginToken)).one()
    assert row.expires_at - row.created_at == timedelta(minutes=5)
    auth_session.execute(
        update(LoginToken).values(
            created_at=func.now() - timedelta(minutes=10),
            expires_at=func.now() - timedelta(minutes=5),
        )
    )
    auth_session.commit()
    assert _consume(web, _token(url)).status_code == 401


def test_a_newer_link_kills_the_earlier_one(web):
    first = web.post(PATH, headers=tma(make_init_data())).json()["url"]
    second = web.post(PATH, headers=tma(make_init_data())).json()["url"]
    assert _consume(web, _token(first)).status_code == 401
    assert _consume(web, _token(second)).status_code == 200


def test_the_endpoint_is_throttled_with_retry_after(web, auth_session):
    for _ in range(LOGIN_LIMIT):
        assert web.post(PATH, headers=tma(make_init_data())).status_code == 200
    response = web.post(PATH, headers=tma(make_init_data()))
    assert response.status_code == 429
    assert 1 <= int(response.headers["retry-after"]) <= LOGIN_WINDOW.total_seconds()
    assert "url" not in response.text
    assert _count(auth_session) == LOGIN_LIMIT


def test_the_endpoint_works_again_once_the_oldest_link_leaves_the_window(web, auth_session):
    for _ in range(LOGIN_LIMIT):
        web.post(PATH, headers=tma(make_init_data()))
    assert web.post(PATH, headers=tma(make_init_data())).status_code == 429
    oldest = auth_session.scalars(select(LoginToken).order_by(LoginToken.id)).first()
    oldest.created_at = oldest.created_at - LOGIN_WINDOW - timedelta(minutes=1)
    auth_session.commit()
    assert web.post(PATH, headers=tma(make_init_data())).status_code == 200


def test_the_throttle_is_shared_with_the_bot(web, auth_session):
    for _ in range(LOGIN_LIMIT - 1):
        result = service.issue_login_link(
            auth_session, telegram_id=4242, first_name="Mario", username="mario"
        )
        assert isinstance(result, service.LoginIssued)
    assert web.post(PATH, headers=tma(make_init_data())).status_code == 200
    assert web.post(PATH, headers=tma(make_init_data())).status_code == 429
    again = service.issue_login_link(
        auth_session, telegram_id=4242, first_name="Mario", username="mario"
    )
    assert isinstance(again, service.LoginThrottled)


def test_links_from_the_endpoint_count_against_the_bot(web, auth_session):
    for _ in range(LOGIN_LIMIT):
        assert web.post(PATH, headers=tma(make_init_data())).status_code == 200
    result = service.issue_login_link(
        auth_session, telegram_id=4242, first_name="Mario", username="mario"
    )
    assert isinstance(result, service.LoginThrottled)
    assert 1 <= result.retry_after_s <= LOGIN_WINDOW.total_seconds()


def test_unset_origin_is_a_503_and_issues_nothing(build_app, auth_session):
    settings = make_settings(ENV="dev", WEBAPP_ORIGIN=None)
    client = TestClient(build_app(settings))
    response = client.post(PATH, headers=tma(make_init_data()))
    assert response.status_code == 503
    assert _count(auth_session) == 0


def test_logs_never_hold_the_token_or_the_link(web, loud_logs):
    ok = web.post(PATH, headers=tma(make_init_data()))
    url = ok.json()["url"]
    token = _token(url)
    for _ in range(LOGIN_LIMIT):
        web.post(PATH, headers=tma(make_init_data()))
    assert web.post(PATH, headers=tma(make_init_data())).status_code == 429
    assert loud_logs.records
    assert token not in loud_logs.text
    assert url not in loud_logs.text
    assert "/auth/magic/#" not in loud_logs.text
