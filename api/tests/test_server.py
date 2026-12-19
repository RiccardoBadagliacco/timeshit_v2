import json
from contextlib import asynccontextmanager
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.main import ConfigError
from app.security.headers import API_CSP
from app.server import create_server
from app.services.map_proxy import MapProxy
from app.settings import Settings
from tests.auth.helpers import FAKE_TOKEN, GROUP_ID, ORIGIN
from tests.oscar.ws_support import Tracked, finished

POLICIES = {
    "app": "default-src 'none'; script-src 'self' 'sha256-app'",
    "login": "default-src 'none'; script-src 'self' https://telegram.org 'sha256-login'",
    "magic": "default-src 'none'; script-src 'self' 'sha256-magic'",
}
SECRET_FILE = "do-not-leak"


def write(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body)


@pytest.fixture
def export(tmp_path: Path) -> Path:
    out = tmp_path / "site" / "out"
    write(out / "index.html", "<h1>home</h1>")
    write(out / "404.html", "<h1>nothing here</h1>")
    write(out / "tu" / "index.html", "<h1>tu</h1>")
    write(out / "login" / "index.html", "<h1>login</h1>")
    write(out / "auth" / "magic" / "index.html", "<h1>magic</h1>")
    write(out / "_next" / "static" / "chunks" / "app.js", "console.log(1)")
    write(out / "maplibre-gl-worker.js", "self.x = 1")
    (out / "empty").mkdir()
    write(tmp_path / "site" / "outside.txt", SECRET_FILE)
    write(tmp_path / "site" / "outside-prefix" / "x.txt", SECRET_FILE)
    return out


@pytest.fixture
def csp_file(tmp_path: Path) -> Path:
    path = tmp_path / "site" / "csp.generated.json"
    write(path, json.dumps(POLICIES))
    return path


def settings(**overrides: object) -> Settings:
    base: dict[str, object] = {
        "ENV": "dev",
        "DATABASE_URL": "postgresql+psycopg://u:p@localhost/db",
    }
    return Settings(_env_file=None, **(base | overrides))


def production(**overrides: object) -> Settings:
    return settings(
        ENV="production",
        TELEGRAM_BOT_TOKEN=FAKE_TOKEN,
        TELEGRAM_GROUP_CHAT_ID=GROUP_ID,
        WEBAPP_ORIGIN=ORIGIN,
        **overrides,
    )


@pytest.fixture
def client(export: Path, csp_file: Path) -> TestClient:
    app = create_server(settings(STATIC_DIR=str(export), STATIC_CSP_FILE=str(csp_file)))
    return TestClient(app, follow_redirects=False)


def test_the_site_is_served_from_the_root(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.text == "<h1>home</h1>"
    assert response.headers["content-type"].startswith("text/html")


def test_a_nested_route_is_served_from_its_index(client):
    assert client.get("/tu/").text == "<h1>tu</h1>"
    assert client.get("/auth/magic/").text == "<h1>magic</h1>"


def test_a_route_without_the_trailing_slash_redirects_to_it(client):
    response = client.get("/tu")
    assert response.status_code in (307, 308)
    assert response.headers["location"].endswith("/tu/")


def test_a_missing_page_is_the_404_page_with_status_404(client):
    response = client.get("/nope/")
    assert response.status_code == 404
    assert response.text == "<h1>nothing here</h1>"


def test_a_directory_without_an_index_is_not_listed(client):
    for path in ("/empty/", "/empty", "/_next/", "/_next/static/"):
        response = client.get(path)
        assert response.status_code in (307, 308, 404)
        if response.status_code == 404:
            assert response.text == "<h1>nothing here</h1>"


@pytest.mark.parametrize(
    "path",
    [
        "/../outside.txt",
        "/..%2foutside.txt",
        "/%2e%2e/outside.txt",
        "/tu/../../outside.txt",
        "/_next/../../outside.txt",
        "/..%5coutside.txt",
        "/%2e%2e%2foutside-prefix/x.txt",
        "//etc/passwd",
        "/%00",
    ],
)
def test_nothing_outside_the_export_is_ever_served(client, path):
    response = client.get(path)
    assert SECRET_FILE not in response.text
    assert response.status_code != 200 or response.text.startswith("<h1>")


def test_only_get_and_head_reach_the_files(client):
    assert client.head("/").status_code == 200
    assert client.post("/").status_code == 405
    assert client.delete("/tu/").status_code == 405


def test_the_api_lives_under_the_prefix(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_answers_head_for_uptime_monitors(client):
    response = client.head("/api/health")
    assert response.status_code == 200
    assert response.content == b""


def test_the_api_is_not_also_served_at_the_root(client):
    response = client.get("/health")
    assert response.status_code == 404
    assert response.text == "<h1>nothing here</h1>"


def test_the_bare_prefix_reaches_the_api_and_lookalikes_do_not(client):
    assert client.get("/api").status_code == 404
    assert client.get("/api").headers["content-type"] == "application/json"
    assert client.get("/apix/health").text == "<h1>nothing here</h1>"
    assert client.get("/API/health").text == "<h1>nothing here</h1>"


def test_an_unknown_api_route_is_the_api_404_not_the_site(client):
    response = client.get("/api/nope")
    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


def test_api_responses_keep_the_api_policy(client):
    headers = client.get("/api/health").headers
    assert headers["content-security-policy"] == API_CSP
    assert headers["cache-control"] == "no-store"
    assert headers["x-content-type-options"] == "nosniff"


def test_each_page_type_gets_its_own_generated_policy(client):
    assert client.get("/").headers["content-security-policy"] == POLICIES["app"]
    assert client.get("/tu/").headers["content-security-policy"] == POLICIES["app"]
    assert client.get("/login/").headers["content-security-policy"] == POLICIES["login"]
    assert client.get("/auth/magic/").headers["content-security-policy"] == POLICIES["magic"]
    assert client.get("/nope/").headers["content-security-policy"] == POLICIES["app"]
    assert client.get("/_next/static/chunks/app.js").headers["content-security-policy"] == (
        POLICIES["app"]
    )


def test_a_lookalike_of_the_login_page_gets_the_app_policy(client):
    assert client.get("/loginx/").headers["content-security-policy"] == POLICIES["app"]
    assert client.get("/auth/magical/").headers["content-security-policy"] == POLICIES["app"]


def test_static_pages_carry_the_hardening_headers(client):
    headers = client.get("/tu/").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["referrer-policy"] == "no-referrer"


def test_hashed_assets_are_immutable_and_pages_are_revalidated(client):
    assert client.get("/_next/static/chunks/app.js").headers["cache-control"] == (
        "public, max-age=31536000, immutable"
    )
    assert client.get("/tu/").headers["cache-control"] == "no-cache"
    assert client.get("/maplibre-gl-worker.js").headers["cache-control"] == "no-cache"
    assert client.get("/nope/").headers["cache-control"] == "no-store"


def test_a_revalidated_page_can_be_not_modified(client):
    first = client.get("/tu/")
    again = client.get("/tu/", headers={"If-None-Match": first.headers["etag"]})
    assert again.status_code == 304


def test_hsts_covers_the_site_in_production(export, csp_file):
    app = create_server(
        production(STATIC_DIR=str(export), STATIC_CSP_FILE=str(csp_file), COOKIE_SECURE=True)
    )
    client = TestClient(app, base_url="https://testserver")
    assert "max-age=" in client.get("/tu/").headers["strict-transport-security"]
    assert "max-age=" in client.get("/api/health").headers["strict-transport-security"]


def test_without_a_static_dir_only_the_api_answers(client_without_static):
    assert client_without_static.get("/api/health").status_code == 200
    response = client_without_static.get("/")
    assert response.status_code == 404
    assert response.headers["content-security-policy"] == API_CSP


@pytest.fixture
def client_without_static() -> TestClient:
    return TestClient(create_server(settings()))


def test_the_api_lifespan_runs_inside_the_server(export, csp_file, monkeypatch):
    closed = AsyncMock()
    monkeypatch.setattr(MapProxy, "aclose", closed)
    app = create_server(settings(STATIC_DIR=str(export), STATIC_CSP_FILE=str(csp_file)))
    with TestClient(app):
        closed.assert_not_awaited()
    closed.assert_awaited_once()


def test_a_static_dir_needs_the_policies_file(export):
    with pytest.raises(ConfigError, match="STATIC_CSP_FILE"):
        create_server(settings(STATIC_DIR=str(export)))


def test_a_missing_static_dir_stops_the_boot(tmp_path, csp_file):
    with pytest.raises(ConfigError, match="STATIC_DIR"):
        create_server(
            settings(STATIC_DIR=str(tmp_path / "missing"), STATIC_CSP_FILE=str(csp_file))
        )


@pytest.mark.parametrize(
    "body",
    [
        "not json",
        "[]",
        json.dumps({"app": POLICIES["app"], "login": POLICIES["login"]}),
        json.dumps({**POLICIES, "magic": 5}),
        json.dumps({**POLICIES, "magic": ""}),
    ],
)
def test_unusable_policies_stop_the_boot_without_echoing_them(export, tmp_path, body):
    bad = tmp_path / "bad.json"
    bad.write_text(body)
    with pytest.raises(ConfigError, match="STATIC_CSP_FILE") as exc:
        create_server(settings(STATIC_DIR=str(export), STATIC_CSP_FILE=str(bad)))
    assert body not in str(exc.value)


def test_a_missing_policies_file_stops_the_boot(export, tmp_path):
    with pytest.raises(ConfigError, match="STATIC_CSP_FILE"):
        create_server(
            settings(STATIC_DIR=str(export), STATIC_CSP_FILE=str(tmp_path / "missing.json"))
        )


def bot_settings(**overrides: object) -> Settings:
    base: dict[str, object] = {
        "TELEGRAM_WEBHOOK_SECRET": "test-webhook-secret_0123456789",
        "TELEGRAM_WEBHOOK_URL": "https://timeshit.example/api/telegram/webhook",
        "RUN_BOT_IN_PROCESS": True,
        "SCHEDULER_ENABLED": False,
    }
    return production(**(base | overrides))


@pytest.fixture
def started(monkeypatch):
    calls: list[str] = []

    @asynccontextmanager
    async def fake_run_in_process(settings):
        calls.append("start")
        yield
        calls.append("stop")

    monkeypatch.setattr("app.server.run_in_process", fake_run_in_process)
    return calls


def test_the_bot_runs_for_exactly_as_long_as_the_server_does(started):
    app = create_server(bot_settings())
    assert started == []
    with TestClient(app) as client:
        assert started == ["start"]
        assert client.get("/api/health").status_code == 200
    assert started == ["start", "stop"]


def test_the_bot_stays_off_unless_asked_for(started):
    with TestClient(create_server(production())) as client:
        assert client.get("/api/health").status_code == 200
    assert started == []


def test_the_api_cleanup_still_runs_after_the_bot_stopped(started, monkeypatch):
    closed = AsyncMock(side_effect=lambda: started.append("api closed"))
    monkeypatch.setattr(MapProxy, "aclose", closed)
    with TestClient(create_server(bot_settings())):
        pass
    assert started == ["start", "stop", "api closed"]


def test_an_unconfigured_bot_stops_the_boot_with_the_missing_names(monkeypatch):
    from app.bot.runtime import ConfigurationError

    with pytest.raises(ConfigurationError, match="TELEGRAM_WEBHOOK_SECRET"):
        with TestClient(create_server(bot_settings(TELEGRAM_WEBHOOK_SECRET=None))):
            pytest.fail("must not serve")


DEV_ORIGIN = "http://localhost:3000"


def hello(ws, ticket: str) -> list[dict]:
    ws.send_json({"type": "hello", "ticket": ticket})
    return [ws.receive_json(), ws.receive_json()]


def test_the_oscar_socket_works_through_the_single_origin_under_api(export, csp_file):
    app = create_server(settings(STATIC_DIR=str(export), STATIC_CSP_FILE=str(csp_file)))
    with TestClient(Tracked(app)) as client:
        ticket = app.state.api.state.oscar.tickets.issue(user_id=1, name="Ann", role="cam")
        session = client.websocket_connect("/api/oscar/ws", headers={"origin": DEV_ORIGIN})
        with finished(session) as ws:
            welcome, theme = hello(ws, ticket)
            assert (welcome["type"], welcome["role"], theme["type"]) == ("welcome", "cam", "theme")
            assert len(app.state.api.state.oscar.hub.peers) == 1
        assert client.get("/tu/").text == "<h1>tu</h1>"


def test_the_origin_is_still_checked_behind_the_prefix(export, csp_file):
    app = create_server(settings(STATIC_DIR=str(export), STATIC_CSP_FILE=str(csp_file)))
    with TestClient(app) as client:
        for headers in ({"origin": "https://evil.example"}, {}):
            with pytest.raises(WebSocketDisconnect):
                client.websocket_connect("/api/oscar/ws", headers=headers).__enter__()


@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/oscar/ws",
        "/tu/",
        "/missing/",
        "/_next/static/chunks/app.js",
        "/apix/oscar/ws",
        "/API/oscar/ws",
        "/api/nope",
    ],
)
def test_a_websocket_anywhere_else_is_refused_cleanly(export, csp_file, path):
    app = create_server(settings(STATIC_DIR=str(export), STATIC_CSP_FILE=str(csp_file)))
    with TestClient(app) as client:
        with pytest.raises(WebSocketDisconnect):
            client.websocket_connect(path, headers={"origin": DEV_ORIGIN}).__enter__()
        assert client.get("/tu/").status_code == 200


def test_a_websocket_is_refused_cleanly_without_a_static_dir_too():
    with TestClient(create_server(settings())) as client:
        with pytest.raises(WebSocketDisconnect):
            client.websocket_connect("/oscar/ws", headers={"origin": DEV_ORIGIN}).__enter__()
        assert client.get("/api/health").status_code == 200
