import logging

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.auth.deps import rate_limit_write
from app.main import ConfigError, create_app
from app.models import AppUser
from tests.auth.helpers import FAKE_TOKEN, ORIGIN, make_init_data, make_settings, tma


def _user(session, telegram_id: int) -> AppUser | None:
    return session.scalars(select(AppUser).where(AppUser.telegram_id == telegram_id)).one_or_none()


def _assert_401(response):
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "tma"


def test_member_gets_200_and_is_upserted(client, auth_session, checker):
    response = client.get("/me/whoami", headers=tma(make_init_data()))
    assert response.status_code == 200
    user = _user(auth_session, 4242)
    assert user is not None
    assert response.json() == {"id": user.id, "username": "mario", "is_member": True}
    assert user.first_name == "Mario"
    assert checker.calls == [4242]


def test_upsert_updates_profile_of_existing_user(client, auth_session):
    auth_session.add(AppUser(telegram_id=4242, username="old", first_name="Old", legacy_id=7))
    auth_session.commit()
    user = {"id": 4242, "username": "new", "first_name": "New"}
    response = client.get("/me/whoami", headers=tma(make_init_data(user=user)))
    assert response.status_code == 200
    stored = _user(auth_session, 4242)
    auth_session.refresh(stored)
    assert (stored.username, stored.first_name, stored.legacy_id) == ("new", "New", 7)
    assert stored.is_member is True
    assert response.json()["id"] == stored.id


def test_non_member_forbidden_and_not_persisted(client, auth_session, checker):
    checker.result = False
    response = client.get("/me/whoami", headers=tma(make_init_data()))
    assert response.status_code == 403
    assert _user(auth_session, 4242) is None


def test_former_member_is_demoted(client, auth_session, checker):
    auth_session.add(AppUser(telegram_id=4242, is_member=True))
    auth_session.commit()
    checker.result = False
    assert client.get("/me/whoami", headers=tma(make_init_data())).status_code == 403
    stored = _user(auth_session, 4242)
    auth_session.refresh(stored)
    assert stored.is_member is False


def test_telegram_down_falls_back_to_known_member(client, auth_session, checker):
    auth_session.add(AppUser(telegram_id=4242, is_member=True))
    auth_session.commit()
    checker.result = None
    assert client.get("/me/whoami", headers=tma(make_init_data())).status_code == 200


def test_telegram_down_never_verified_is_forbidden(client, auth_session, checker):
    checker.result = None
    assert client.get("/me/whoami", headers=tma(make_init_data())).status_code == 403
    auth_session.add(AppUser(telegram_id=4242, is_member=False))
    auth_session.commit()
    assert client.get("/me/whoami", headers=tma(make_init_data())).status_code == 403


def test_missing_header_is_401(client):
    _assert_401(client.get("/me/whoami"))


@pytest.mark.parametrize(
    "header",
    ["tma", "tma ", "Bearer abc", "tma garbage", "tma hash=" + "0" * 64 + "&auth_date=1"],
)
def test_malformed_header_is_401(client, header):
    _assert_401(client.get("/me/whoami", headers={"Authorization": header}))


def test_wrong_token_signature_is_401(client):
    _assert_401(client.get("/me/whoami", headers=tma(make_init_data(token="1:other"))))


def test_expired_init_data_is_401(client):
    _assert_401(client.get("/me/whoami", headers=tma(make_init_data(auth_date=1_000_000))))


def test_client_supplied_ids_do_not_change_identity(client, auth_session):
    auth_session.add(AppUser(telegram_id=1, is_member=True))
    auth_session.commit()
    response = client.get(
        "/me/whoami?user_id=1&telegram_id=1&id=1",
        headers={**tma(make_init_data()), "X-Telegram-Id": "1"},
    )
    assert response.status_code == 200
    assert response.json()["id"] == _user(auth_session, 4242).id


def test_dev_bypass_works_only_in_dev(build_app, auth_session):
    dev = TestClient(build_app(make_settings(ENV="dev", DEV_AUTH_TELEGRAM_ID=555)))
    response = dev.get("/me/whoami", headers={"X-Dev-Auth": "1"})
    assert response.status_code == 200
    assert response.json()["id"] == _user(auth_session, 555).id
    _assert_401(dev.get("/me/whoami"))
    _assert_401(dev.get("/me/whoami", headers={"X-Dev-Auth": "0"}))

    dev_no_id = TestClient(build_app(make_settings(ENV="dev")))
    _assert_401(dev_no_id.get("/me/whoami", headers={"X-Dev-Auth": "1"}))


@pytest.mark.parametrize("env", ["production", "staging", "test"])
def test_app_refuses_bypass_outside_dev(env):
    with pytest.raises(ConfigError, match="DEV_AUTH_TELEGRAM_ID"):
        create_app(make_settings(ENV=env, DEV_AUTH_TELEGRAM_ID=555))


@pytest.mark.parametrize(
    "missing", ["TELEGRAM_BOT_TOKEN", "TELEGRAM_GROUP_CHAT_ID", "WEBAPP_ORIGIN"]
)
def test_app_refuses_missing_config_in_production(missing):
    with pytest.raises(ConfigError, match=missing) as exc:
        create_app(make_settings(**{missing: None}))
    assert FAKE_TOKEN not in str(exc.value)


@pytest.mark.parametrize(
    "origin", ["http://pooplog.example", "https://pooplog.example/", "https://x.example/app", "*"]
)
def test_app_refuses_non_origin_webapp_origin_in_production(origin):
    with pytest.raises(ConfigError, match="WEBAPP_ORIGIN"):
        create_app(make_settings(WEBAPP_ORIGIN=origin))


def test_production_hides_docs(client):
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404


def test_cors_allows_only_webapp_origin(client):
    ok = client.get("/health", headers={"Origin": ORIGIN})
    assert ok.headers["access-control-allow-origin"] == ORIGIN
    assert ok.headers["access-control-allow-credentials"] == "true"

    evil = client.get("/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in evil.headers

    preflight = client.options(
        "/me/whoami",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )
    assert "access-control-allow-origin" not in preflight.headers


def test_cors_dev_also_allows_localhost(build_app):
    dev = TestClient(build_app(make_settings(ENV="dev")))
    response = dev.get("/health", headers={"Origin": "http://localhost:3000"})
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    prod_like = TestClient(build_app())
    response = prod_like.get("/health", headers={"Origin": "http://localhost:3000"})
    assert "access-control-allow-origin" not in response.headers


def test_security_headers(client):
    headers = client.get("/health").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["referrer-policy"] == "no-referrer"
    assert "frame-ancestors 'none'" in headers["content-security-policy"]
    assert headers["cache-control"] == "no-store"
    assert "strict-transport-security" in headers
    assert "x-frame-options" not in headers


def test_rate_limit_write_returns_429(build_app):
    app = build_app()

    @app.post("/test-write", dependencies=[Depends(rate_limit_write)])
    def write() -> dict[str, bool]:
        return {"ok": True}

    client = TestClient(app)
    headers = tma(make_init_data())
    statuses = [client.post("/test-write", headers=headers).status_code for _ in range(31)]
    assert statuses[:30] == [200] * 30
    assert statuses[30] == 429
    limited = client.post("/test-write", headers=headers)
    assert int(limited.headers["retry-after"]) >= 1

    other = tma(make_init_data(user={"id": 9999, "first_name": "Other"}))
    assert client.post("/test-write", headers=other).status_code == 200


def test_unhandled_error_is_generic_500(build_app, caplog, monkeypatch):
    monkeypatch.setattr(logging.getLogger("app.main"), "disabled", False)
    app = build_app()

    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError("secret internal detail")

    response = TestClient(app, raise_server_exceptions=False).get("/boom")
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal Server Error"}
    assert "secret internal detail" not in response.text
    assert any("unhandled error on GET /boom" in r.getMessage() for r in caplog.records)


def test_unhandled_500_is_not_cacheable_nor_sniffable(build_app):
    # Starlette answers unhandled errors outside the middleware stack, so the headers must be
    # set on the response itself.
    app = build_app()

    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError("secret internal detail")

    response = TestClient(app, raise_server_exceptions=False).get("/boom")
    assert response.status_code == 500
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"


def test_bot_token_absent_from_logs_and_responses(client, caplog):
    caplog.set_level(logging.DEBUG)
    responses = [
        client.get("/me/whoami", headers=tma(make_init_data())),
        client.get("/me/whoami", headers=tma(make_init_data(token="1:other"))),
        client.get("/me/whoami", headers={"Authorization": "tma junk"}),
    ]
    assert FAKE_TOKEN not in caplog.text
    for response in responses:
        assert FAKE_TOKEN not in response.text
        assert FAKE_TOKEN not in str(response.headers)
