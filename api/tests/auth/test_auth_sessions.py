import hashlib
import logging
from datetime import timedelta

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update

from app.auth.deps import rate_limit_write
from app.main import ConfigError, create_app
from app.models import AppUser, WebSession
from tests.auth.helpers import (
    CSRF_COOKIE,
    ORIGIN,
    SESSION_COOKIE,
    make_init_data,
    make_settings,
    make_widget_data,
    tma,
)


def _login(web) -> None:
    response = web.post(
        "/auth/telegram-widget", json=make_widget_data(), headers={"Origin": ORIGIN}
    )
    assert response.status_code == 200


def _csrf(web, origin: str = ORIGIN) -> dict[str, str]:
    return {"Origin": origin, "X-CSRF-Token": web.cookies.get(CSRF_COOKIE)}


def _current(auth_session) -> WebSession:
    return auth_session.scalars(select(WebSession).order_by(WebSession.id.desc())).first()


@pytest.fixture
def write_app(build_app):
    app = build_app()

    @app.post("/test-write", dependencies=[Depends(rate_limit_write)])
    def write() -> dict[str, bool]:
        return {"ok": True}

    return app


@pytest.fixture
def wclient(write_app) -> TestClient:
    return TestClient(write_app, base_url="https://testserver")


def _set_cookie_headers(response) -> dict[str, str]:
    return {h.split("=", 1)[0]: h for h in response.headers.get_list("set-cookie")}


def test_cookie_flags(web, auth_session):
    response = web.post(
        "/auth/telegram-widget", json=make_widget_data(), headers={"Origin": ORIGIN}
    )
    cookies = _set_cookie_headers(response)
    session_cookie = cookies[SESSION_COOKIE].lower()
    csrf_cookie = cookies[CSRF_COOKIE].lower()
    for header in (session_cookie, csrf_cookie):
        assert "secure" in header
        assert "path=/" in header
        assert "samesite=lax" in header
        assert "max-age=604800" in header
        assert "domain=" not in header
    assert "httponly" in session_cookie
    assert "httponly" not in csrf_cookie


def test_tokens_stored_only_as_sha256(web, auth_session):
    _login(web)
    row = _current(auth_session)
    raw = web.cookies.get(SESSION_COOKIE)
    csrf = web.cookies.get(CSRF_COOKIE)
    assert len(raw) >= 43 and raw != csrf
    assert row.token_hash == hashlib.sha256(raw.encode()).digest()
    assert row.csrf_hash == hashlib.sha256(csrf.encode()).digest()


def test_session_ttl_is_absolute(web, auth_session):
    _login(web)
    row = _current(auth_session)
    assert row.expires_at - row.created_at == timedelta(days=7)


def test_cookie_session_authenticates_get(web, auth_session):
    _login(web)
    response = web.get("/me/whoami")
    assert response.status_code == 200
    assert response.json()["username"] == "mario"


@pytest.mark.parametrize("field", ["expires_at", "revoked_at"])
def test_expired_or_revoked_session_is_401(web, auth_session, field):
    _login(web)
    row = _current(auth_session)
    if field == "expires_at":
        values = {
            "created_at": func.now() - timedelta(days=8),
            "expires_at": func.now() - timedelta(days=1),
        }
    else:
        values = {"revoked_at": func.now()}
    auth_session.execute(update(WebSession).where(WebSession.id == row.id).values(**values))
    auth_session.commit()
    assert web.get("/me/whoami").status_code == 401


@pytest.mark.parametrize("value", ["garbage", "x" * 500, ""])
def test_unknown_cookie_is_401(web, value):
    web.cookies.set(SESSION_COOKIE, value)
    assert web.get("/me/whoami").status_code == 401


def test_post_via_cookie_requires_csrf(wclient):
    _login(wclient)
    assert wclient.post("/test-write", headers={"Origin": ORIGIN}).status_code == 403
    wrong = {"Origin": ORIGIN, "X-CSRF-Token": "nope"}
    assert wclient.post("/test-write", headers=wrong).status_code == 403
    assert wclient.post("/test-write", headers=_csrf(wclient)).status_code == 200


def test_csrf_header_must_match_session_not_just_cookie(wclient):
    _login(wclient)
    forged = "forged-token-value"
    wclient.cookies.set(CSRF_COOKIE, forged)
    headers = {"Origin": ORIGIN, "X-CSRF-Token": forged}
    assert wclient.post("/test-write", headers=headers).status_code == 403


@pytest.mark.parametrize("origin", ["https://evil.example", "null", None])
def test_post_via_cookie_rejects_foreign_or_missing_origin(wclient, origin):
    _login(wclient)
    headers = {"X-CSRF-Token": wclient.cookies.get(CSRF_COOKIE)}
    if origin:
        headers["Origin"] = origin
    assert wclient.post("/test-write", headers=headers).status_code == 403


def test_tma_post_needs_no_csrf(wclient):
    assert wclient.post("/test-write", headers=tma(make_init_data())).status_code == 200
    _login(wclient)
    assert wclient.post("/test-write", headers=tma(make_init_data())).status_code == 200


def test_last_seen_updated_at_most_every_5_minutes(web, auth_session):
    _login(web)
    row = _current(auth_session)
    stale = auth_session.scalar(select(func.now() - timedelta(minutes=4)))
    auth_session.execute(
        update(WebSession).where(WebSession.id == row.id).values(last_seen_at=stale)
    )
    auth_session.commit()
    web.get("/me/whoami")
    auth_session.refresh(row)
    assert row.last_seen_at == stale

    older = auth_session.scalar(select(func.now() - timedelta(minutes=6)))
    auth_session.execute(
        update(WebSession).where(WebSession.id == row.id).values(last_seen_at=older)
    )
    auth_session.commit()
    web.get("/me/whoami")
    auth_session.refresh(row)
    assert row.last_seen_at > older


def test_user_agent_truncated(web, auth_session):
    response = web.post(
        "/auth/telegram-widget",
        json=make_widget_data(),
        headers={"Origin": ORIGIN, "User-Agent": "A" * 500},
    )
    assert response.status_code == 200
    assert _current(auth_session).user_agent == "A" * 200


def test_logout_revokes_and_clears(web, auth_session):
    _login(web)
    row = _current(auth_session)
    assert web.post("/auth/logout", headers={"Origin": ORIGIN}).status_code == 403
    response = web.post("/auth/logout", headers=_csrf(web))
    assert response.status_code == 204
    cleared = _set_cookie_headers(response)
    assert "max-age=0" in cleared[SESSION_COOKIE].lower()
    assert "max-age=0" in cleared[CSRF_COOKIE].lower()
    auth_session.refresh(row)
    assert row.revoked_at is not None
    web.cookies.set(SESSION_COOKIE, "dummy")
    assert web.get("/me/whoami").status_code == 401


def test_logout_without_session_just_clears(web):
    assert web.post("/auth/logout").status_code == 204


def test_logout_all_and_session_list(build_app, auth_session):
    app = build_app()
    a = TestClient(app, base_url="https://testserver", headers={"User-Agent": "browser-a"})
    b = TestClient(app, base_url="https://testserver", headers={"User-Agent": "browser-b"})
    _login(a)
    _login(b)

    listed = a.get("/auth/sessions")
    assert listed.status_code == 200
    items = listed.json()
    assert sorted(i["user_agent"] for i in items) == ["browser-a", "browser-b"]
    assert [i["user_agent"] for i in items if i["current"]] == ["browser-a"]
    assert set(items[0]) == {"created_at", "last_seen_at", "user_agent", "current"}

    assert a.post("/auth/logout-all", headers=_csrf(a)).status_code == 204
    assert a.get("/me/whoami").status_code == 401
    assert b.get("/me/whoami").status_code == 401
    active = auth_session.scalar(
        select(func.count()).select_from(WebSession).where(WebSession.revoked_at.is_(None))
    )
    assert active == 0


def test_logout_all_needs_csrf(web):
    _login(web)
    assert web.post("/auth/logout-all", headers={"Origin": ORIGIN}).status_code == 403
    assert web.get("/me/whoami").status_code == 200


def test_removed_from_group_rejects_and_revokes_sessions(web, auth_session, checker):
    _login(web)
    checker.result = False
    assert web.get("/me/whoami").status_code == 403
    user = auth_session.scalars(select(AppUser).where(AppUser.telegram_id == 4242)).one()
    auth_session.refresh(user)
    assert user.is_member is False
    assert _current(auth_session).revoked_at is not None
    checker.result = True
    assert web.get("/me/whoami").status_code == 401


def test_session_rechecks_membership_each_request(web, checker):
    _login(web)
    checker.calls.clear()
    web.get("/me/whoami")
    assert checker.calls == [4242]


def test_cookie_secure_false_refused_outside_dev():
    with pytest.raises(ConfigError, match="COOKIE_SECURE"):
        create_app(make_settings(COOKIE_SECURE=False))


def test_dev_insecure_cookies_drop_host_prefix(build_app):
    app = build_app(
        make_settings(ENV="dev", COOKIE_SECURE=False, WEBAPP_ORIGIN="http://localhost:3000")
    )
    client = TestClient(app)
    response = client.post(
        "/auth/telegram-widget",
        json=make_widget_data(),
        headers={"Origin": "http://localhost:3000"},
    )
    assert response.status_code == 200
    cookies = _set_cookie_headers(response)
    assert set(cookies) == {"pl_session", "pl_csrf"}
    assert "secure" not in cookies["pl_session"].lower()
    assert client.get("/me/whoami").status_code == 200


def test_no_tokens_in_logs(wclient, auth_session, caplog, monkeypatch):
    for name in ("app.auth.routes", "app.auth.deps", "app.auth.sessions", "app.main"):
        monkeypatch.setattr(logging.getLogger(name), "disabled", False)
    caplog.set_level(logging.DEBUG)
    _login(wclient)
    session_token = wclient.cookies.get(SESSION_COOKIE)
    csrf_token = wclient.cookies.get(CSRF_COOKIE)
    wclient.get("/me/whoami")
    wclient.post("/test-write", headers=_csrf(wclient))
    wclient.post("/test-write", headers={"Origin": ORIGIN, "X-CSRF-Token": "bad"})
    wclient.post("/auth/magic", json={"token": "not-a-real-token"}, headers={"Origin": ORIGIN})
    wclient.post("/auth/logout", headers=_csrf(wclient))
    row = _current(auth_session)
    secrets_ = [
        session_token,
        csrf_token,
        "not-a-real-token",
        row.token_hash.hex(),
        row.csrf_hash.hex(),
        make_widget_data()["hash"],
    ]
    for value in secrets_:
        assert value not in caplog.text
