import pytest
from fastapi.testclient import TestClient

from app.settings import Settings
from tests.auth.helpers import CSRF_COOKIE, ORIGIN, make_widget_data

REMINDERS_BODY = {"golden_hour": True, "water": True, "overtake": True, "sunday_bulletin": False}

READS = [
    "/bulletin",
    "/bulletin?season=2026",
    "/reminders",
    "/challenge",
    "/challenge?season=2026",
    "/challenge/weeks",
    "/challenge/weeks?season=2026",
]
WRITES = [
    ("PUT", "/reminders", REMINDERS_BODY),
    ("DELETE", "/water/last", None),
]


def _call(client, method, url, body, headers=None):
    return client.request(method, url, json=body, headers=headers)


@pytest.mark.parametrize("url", READS)
def test_reads_need_authentication(client, url):
    response = client.get(url)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "tma"


@pytest.mark.parametrize(("method", "url", "body"), WRITES)
def test_writes_need_authentication(client, method, url, body):
    assert _call(client, method, url, body).status_code == 401


@pytest.mark.parametrize("url", READS)
def test_reads_are_not_implemented_yet(client, auth, url):
    response = client.get(url, headers=auth())
    assert response.status_code == 501
    assert response.json() == {"detail": "not_implemented"}


@pytest.mark.parametrize(("method", "url", "body"), WRITES)
def test_writes_are_not_implemented_yet(client, auth, method, url, body):
    response = _call(client, method, url, body, auth())
    assert response.status_code == 501
    assert response.json() == {"detail": "not_implemented"}


def test_reminders_body_is_validated_before_the_stub(client, auth):
    for body in ({}, {**REMINDERS_BODY, "water": "yes"}, {**REMINDERS_BODY, "water": 1}):
        assert client.put("/reminders", json=body, headers=auth()).status_code == 422


def test_unknown_season_param_is_validated(client, auth):
    assert client.get("/bulletin?season=1", headers=auth()).status_code == 422
    assert client.get("/challenge?season=abc", headers=auth()).status_code == 422


@pytest.mark.parametrize(("method", "url", "body"), WRITES)
def test_cookie_sessions_need_csrf_on_writes(client, method, url, body):
    web = TestClient(client.app, base_url="https://testserver")
    login = web.post("/auth/telegram-widget", json=make_widget_data(), headers={"Origin": ORIGIN})
    assert login.status_code == 200
    no_csrf = {"Origin": ORIGIN}
    forged = {"Origin": ORIGIN, "X-CSRF-Token": "nope"}
    assert _call(web, method, url, body, no_csrf).status_code == 403
    assert _call(web, method, url, body, forged).status_code == 403
    csrf = {"Origin": ORIGIN, "X-CSRF-Token": web.cookies.get(CSRF_COOKIE)}
    assert _call(web, method, url, body, csrf).status_code == 501


def test_scheduler_is_on_by_default(monkeypatch):
    monkeypatch.delenv("SCHEDULER_ENABLED", raising=False)
    assert Settings(_env_file=None, DATABASE_URL="postgresql+psycopg://x").SCHEDULER_ENABLED is True
    monkeypatch.setenv("SCHEDULER_ENABLED", "false")
    assert (
        Settings(_env_file=None, DATABASE_URL="postgresql+psycopg://x").SCHEDULER_ENABLED is False
    )
