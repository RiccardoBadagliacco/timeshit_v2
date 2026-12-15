import gzip
import json
import logging
import re
import time
from collections.abc import Callable

import httpx
import pytest
from fastapi.testclient import TestClient

from app.db import get_session
from app.main import create_app
from app.services.map_cache import DiskCache
from app.services.map_proxy import FONTSTACK, USER_AGENT, MapProxy
from tests.auth.helpers import FakeChecker, make_settings

BUILD = "20260101_000000_pt"
TILEJSON = {"tiles": [f"https://tiles.openfreemap.org/planet/{BUILD}/{{z}}/{{x}}/{{y}}.pbf"]}
TILE = b"\x1a\x04tile-bytes"
GLYPHS = b"\x0a\x03glyphs"
ORIGIN = "https://pooplog.example"


def reply(status: int, body: bytes, **headers: str) -> httpx.Response:
    # A streamed body, like a real connection's: a pre-read one could not be read raw.
    return httpx.Response(status, headers=headers, stream=httpx.ByteStream(body))


class Upstream:
    """Stands in for tiles.openfreemap.org: records every request it receives."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.status = 200
        self.fail: Exception | None = None
        self.tilejson: dict = TILEJSON

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.fail is not None:
            raise self.fail
        if self.status != 200:
            return reply(self.status, b"upstream internal detail: db-7.internal")
        path = request.url.path
        if path == "/planet":
            return reply(
                200, json.dumps(self.tilejson).encode(), **{"content-type": "application/json"}
            )
        if re.fullmatch(rf"/planet/{BUILD}/\d+/\d+/\d+\.pbf", path):
            return reply(200, gzip.compress(TILE), **{"content-encoding": "gzip"})
        if re.fullmatch(r"/fonts/Noto Sans (Regular|Bold|Italic)/\d+-\d+\.pbf", path):
            return reply(200, GLYPHS)
        return reply(404, b"nope")

    def paths(self) -> list[str]:
        return [request.url.path for request in self.requests]


class Clock:
    def __init__(self) -> None:
        self.now = time.time()

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def upstream() -> Upstream:
    return Upstream()


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def build_client(migrated_session, tmp_path, upstream, clock) -> Callable[..., TestClient]:
    def build(*, member: bool = True, **settings: object) -> TestClient:
        app = create_app(make_settings(**settings), membership_checker=FakeChecker(member))
        app.dependency_overrides[get_session] = lambda: migrated_session
        cache = DiskCache(tmp_path / "cache", ttl_s=3600, max_bytes=10_000_000, clock=clock)
        app.state.map_proxy = MapProxy(cache, transport=httpx.MockTransport(upstream.handle))
        return TestClient(app)

    return build


@pytest.fixture
def maps(build_client) -> TestClient:
    return build_client()


GUARDED = [
    "/maps/style.json",
    "/maps/tiles/3/4/2.pbf",
    "/maps/fonts/Noto Sans Regular/0-255.pbf",
]


@pytest.mark.parametrize("url", GUARDED)
def test_every_route_needs_a_session(maps, upstream, url):
    response = maps.get(url)
    assert response.status_code == 401
    assert upstream.requests == []


@pytest.mark.parametrize("url", GUARDED)
def test_outsiders_are_refused(build_client, auth, upstream, url):
    response = build_client(member=False).get(url, headers=auth())
    assert response.status_code == 403
    assert upstream.requests == []


@pytest.mark.parametrize(
    ("url", "status_code"),
    [
        ("/maps/tiles/15/0/0.pbf", 422),
        ("/maps/tiles/-1/0/0.pbf", 422),
        ("/maps/tiles/3/-1/0.pbf", 422),
        ("/maps/tiles/3/0/x.pbf", 422),
        ("/maps/tiles/3/8/0.pbf", 404),
        ("/maps/tiles/3/0/8.pbf", 404),
        ("/maps/tiles/0/1/0.pbf", 404),
        ("/maps/tiles/14/99999999999999999999/0.pbf", 404),
        ("/maps/tiles/3/4/2.png", 404),
        ("/maps/tiles/3/4/2.pbf/extra", 404),
        ("/maps/fonts/Arial/0-255.pbf", 422),
        ("/maps/fonts/Noto Sans Regular/abc.pbf", 422),
        ("/maps/fonts/Noto%20Sans%20Regular%2F..%2Fsecret/0-255.pbf", 404),
        ("/maps/fonts/..%2F..%2Fetc/0-255.pbf", 404),
        ("/maps/fonts/Noto Sans Regular/1-256.pbf", 404),
        ("/maps/fonts/Noto Sans Regular/0-300.pbf", 404),
        ("/maps/fonts/Noto Sans Regular/65536-65791.pbf", 404),
        ("/maps/fonts/Noto Sans Regular/0-255", 404),
    ],
)
def test_invalid_requests_never_reach_the_upstream(maps, auth, upstream, url, status_code):
    assert maps.get(url, headers=auth()).status_code == status_code
    assert upstream.requests == []


def test_a_tile_is_served_as_the_upstream_gzip(maps, auth, upstream):
    response = maps.get("/maps/tiles/3/4/2.pbf", headers=auth())

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/vnd.mapbox-vector-tile"
    assert response.headers["content-encoding"] == "gzip"
    assert "Accept-Encoding" in response.headers["vary"]
    assert response.headers["cache-control"] == "private, max-age=86400"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.content == TILE
    assert upstream.paths() == ["/planet", f"/planet/{BUILD}/3/4/2.pbf"]


def test_a_client_without_gzip_gets_the_decoded_tile(maps, auth):
    headers = auth() | {"Accept-Encoding": "identity"}
    response = maps.get("/maps/tiles/3/4/2.pbf", headers=headers)

    assert response.status_code == 200
    assert "content-encoding" not in response.headers
    assert response.content == TILE


def test_gzip_refused_with_q0_is_not_sent(maps, auth):
    headers = auth() | {"Accept-Encoding": "gzip;q=0, identity"}
    response = maps.get("/maps/tiles/3/4/2.pbf", headers=headers)

    assert "content-encoding" not in response.headers
    assert response.content == TILE


def test_a_second_request_is_served_from_the_cache(maps, auth, upstream):
    first = maps.get("/maps/tiles/3/4/2.pbf", headers=auth())
    calls = len(upstream.requests)
    second = maps.get("/maps/tiles/3/4/2.pbf", headers=auth(telegram_id=777))

    assert first.status_code == second.status_code == 200
    assert second.content == first.content == TILE
    assert second.headers["content-encoding"] == "gzip"
    assert len(upstream.requests) == calls == 2


def test_the_tile_template_is_asked_once_for_many_tiles(maps, auth, upstream):
    for x in range(4):
        assert maps.get(f"/maps/tiles/3/{x}/2.pbf", headers=auth()).status_code == 200

    assert upstream.paths().count("/planet") == 1
    assert len(upstream.requests) == 5


def test_the_cache_survives_a_restart(build_client, auth, upstream, tmp_path, clock):
    build_client().get("/maps/tiles/3/4/2.pbf", headers=auth())
    calls = len(upstream.requests)

    restarted = build_client()
    response = restarted.get("/maps/tiles/3/4/2.pbf", headers=auth())

    assert response.content == TILE
    assert len(upstream.requests) == calls


def test_an_expired_entry_is_fetched_again_and_old_bytes_cover_an_outage(
    maps, auth, upstream, clock
):
    maps.get("/maps/tiles/3/4/2.pbf", headers=auth())
    clock.now += 3601
    maps.get("/maps/tiles/3/4/2.pbf", headers=auth())
    assert upstream.paths().count(f"/planet/{BUILD}/3/4/2.pbf") == 2

    clock.now += 3601
    upstream.status = 503
    response = maps.get("/maps/tiles/3/4/2.pbf", headers=auth())
    assert response.status_code == 200
    assert response.content == TILE


def test_glyphs_are_proxied_and_cached(maps, auth, upstream):
    url = "/maps/fonts/Noto%20Sans%20Bold/256-511.pbf"
    first = maps.get(url, headers=auth())
    second = maps.get(url, headers=auth())

    assert first.status_code == second.status_code == 200
    assert first.headers["content-type"] == "application/x-protobuf"
    assert first.content == GLYPHS
    assert "content-encoding" not in first.headers
    assert upstream.paths() == ["/fonts/Noto Sans Bold/256-511.pbf"]


def test_nothing_of_the_member_goes_upstream(maps, auth, upstream):
    headers = auth() | {
        "Cookie": "__Host-pl_session=secret",
        "Referer": "https://pooplog.example/mappa/",
        "Origin": "https://pooplog.example",
        "X-Forwarded-For": "203.0.113.9",
        "X-Real-IP": "203.0.113.9",
        "Accept-Language": "it-IT",
        "User-Agent": "Mozilla/5.0 (iPhone; personal)",
    }
    assert maps.get("/maps/tiles/3/4/2.pbf?uid=4242&token=abc", headers=headers).status_code == 200
    assert (
        maps.get("/maps/fonts/Noto Sans Regular/0-255.pbf?uid=4242", headers=headers).status_code
        == 200
    )

    assert len(upstream.requests) == 3
    for request in upstream.requests:
        assert request.url.query == b""
        assert request.url.host == "tiles.openfreemap.org"
        assert request.headers["user-agent"] == USER_AGENT
        assert set(request.headers) <= {
            "host",
            "user-agent",
            "accept",
            "accept-encoding",
            "connection",
        }


def test_an_upstream_failure_is_a_generic_502(maps, auth, upstream):
    upstream.status = 503
    response = maps.get("/maps/tiles/3/4/2.pbf", headers=auth())

    assert response.status_code == 502
    assert response.json() == {"detail": "map_unavailable"}
    assert "internal" not in response.text
    assert "openfreemap" not in response.text.lower()


@pytest.mark.parametrize(
    "error",
    [httpx.ConnectError("boom"), httpx.ReadTimeout("slow"), httpx.RemoteProtocolError("bad")],
)
def test_an_unreachable_upstream_is_a_502(maps, auth, upstream, error):
    upstream.fail = error
    for url in ("/maps/tiles/3/4/2.pbf", "/maps/fonts/Noto Sans Regular/0-255.pbf"):
        response = maps.get(url, headers=auth())
        assert response.status_code == 502
        assert response.json() == {"detail": "map_unavailable"}


def test_an_asset_the_upstream_does_not_have_is_a_404(maps, auth, upstream):
    upstream.status = 404
    response = maps.get("/maps/fonts/Noto Sans Italic/65280-65535.pbf", headers=auth())

    assert response.status_code == 404
    assert response.json() == {"detail": "not_found"}


def test_a_tilejson_that_leaves_the_upstream_host_is_refused(maps, auth, upstream):
    upstream.tilejson = {"tiles": ["https://evil.example/{z}/{x}/{y}.pbf"]}
    response = maps.get("/maps/tiles/3/4/2.pbf", headers=auth())

    assert response.status_code == 502
    assert upstream.paths() == ["/planet"]


@pytest.mark.parametrize(
    "tilejson",
    [{}, {"tiles": []}, {"tiles": [3]}, {"tiles": ["https://tiles.openfreemap.org/{z}/{x}.pbf"]}],
)
def test_a_malformed_tilejson_is_a_502(maps, auth, upstream, tilejson):
    upstream.tilejson = tilejson
    assert maps.get("/maps/tiles/3/4/2.pbf", headers=auth()).status_code == 502


def test_failures_are_logged_with_the_tile_and_never_the_user(
    maps, auth, upstream, caplog, monkeypatch
):
    # alembic's fileConfig, run by the migrated database fixture, disables existing loggers.
    monkeypatch.setattr(logging.getLogger("app.services.map_proxy"), "disabled", False)
    maps.get("/maps/tiles/3/0/0.pbf", headers=auth())
    upstream.status = 503
    with caplog.at_level(logging.INFO):
        maps.get("/maps/tiles/3/4/2.pbf", headers=auth(telegram_id=9876543))

    text = " ".join(record.getMessage() for record in caplog.records)
    assert "map upstream z=3 x=4 y=2 status=503" in text
    for secret in ("9876543", "Mario", "mario", "internal"):
        assert secret not in text


def test_the_style_points_every_url_back_at_this_origin(maps, auth):
    response = maps.get("/maps/style.json", headers=auth())

    assert response.status_code == 200
    assert response.headers["cache-control"] == "private, max-age=300"
    style = response.json()
    assert style["version"] == 8
    assert style["sources"]["openmaptiles"]["tiles"] == [
        f"{ORIGIN}/api/maps/tiles/{{z}}/{{x}}/{{y}}.pbf"
    ]
    assert style["glyphs"] == f"{ORIGIN}/api/maps/fonts/{{fontstack}}/{{range}}.pbf"
    assert "sprite" not in style
    assert "openfreemap" not in response.text
    urls = re.findall(r"https?://[^\"]+", response.text)
    assert urls and all(url.startswith(f"{ORIGIN}/api/maps/") for url in urls)


def test_the_public_prefix_is_configurable(build_client, auth):
    root = build_client(MAP_PUBLIC_PREFIX="/").get("/maps/style.json", headers=auth()).json()
    nested = (
        build_client(MAP_PUBLIC_PREFIX="/edge/api").get("/maps/style.json", headers=auth()).json()
    )

    assert root["glyphs"].startswith(f"{ORIGIN}/maps/fonts/")
    assert nested["glyphs"].startswith(f"{ORIGIN}/edge/api/maps/fonts/")


def test_the_style_only_asks_for_fonts_the_proxy_serves(maps, auth):
    style = maps.get("/maps/style.json", headers=auth()).json()
    stacks = {
        ", ".join(layer["layout"]["text-font"])
        for layer in style["layers"]
        if "text-font" in layer.get("layout", {})
    }

    assert stacks
    assert all(re.fullmatch(FONTSTACK, stack) for stack in stacks)
    layer_ids = [layer["id"] for layer in style["layers"]]
    assert len(layer_ids) == len(set(layer_ids))
    assert all(layer.get("source") in (None, "openmaptiles") for layer in style["layers"])
    json.dumps(style)


def test_a_flood_of_requests_is_throttled_per_member(build_client, auth, upstream):
    client = build_client(MAP_RATE_PER_MIN=10)
    codes = [client.get("/maps/style.json", headers=auth()).status_code for _ in range(12)]

    assert codes[:10] == [200] * 10
    assert codes[10:] == [429, 429]
    blocked = client.get("/maps/style.json", headers=auth())
    assert int(blocked.headers["retry-after"]) >= 1
    assert client.get("/maps/style.json", headers=auth(telegram_id=555)).status_code == 200
