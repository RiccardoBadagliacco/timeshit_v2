import pytest

from app.settings import Settings

REMINDERS_BODY = {"golden_hour": True, "water": True, "overtake": True, "sunday_bulletin": False}

READS = [
    "/bulletin",
    "/bulletin?season=2026",
    "/reminders",
]
WRITES = [
    ("PUT", "/reminders", REMINDERS_BODY),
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


@pytest.mark.parametrize(
    ("method", "url"), [("GET", "/water/today"), ("POST", "/water"), ("DELETE", "/water/last")]
)
def test_water_tracking_routes_are_gone(client, auth, method, url):
    assert client.request(method, url, headers=auth()).status_code == 404


def test_unknown_season_param_is_validated(client, auth):
    assert client.get("/bulletin?season=1", headers=auth()).status_code == 422


def test_scheduler_is_on_by_default(monkeypatch):
    monkeypatch.delenv("SCHEDULER_ENABLED", raising=False)
    assert Settings(_env_file=None, DATABASE_URL="postgresql+psycopg://x").SCHEDULER_ENABLED is True
    monkeypatch.setenv("SCHEDULER_ENABLED", "false")
    assert (
        Settings(_env_file=None, DATABASE_URL="postgresql+psycopg://x").SCHEDULER_ENABLED is False
    )
