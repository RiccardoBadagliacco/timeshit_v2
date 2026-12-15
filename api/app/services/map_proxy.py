import asyncio
import gzip
import json
import logging
import time
import zlib
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import httpx

from app.services.map_cache import CacheHit, DiskCache
from app.settings import ApiSettings

logger = logging.getLogger(__name__)

UPSTREAM = "https://tiles.openfreemap.org"
USER_AGENT = "Timeshit-tileproxy/1.0"
MAX_ZOOM = 14
# The tile path carries a build date, so it is read from the TileJSON (cached upstream for an hour).
TEMPLATE_TTL_S = 3600
MAX_BODY_BYTES = 8 * 1024 * 1024
MAX_JSON_BYTES = 1024 * 1024
MAX_CONCURRENT_FETCHES = 8

TILE_MEDIA_TYPE = "application/vnd.mapbox-vector-tile"
GLYPH_MEDIA_TYPE = "application/x-protobuf"

# Only the stacks the style uses: the fontstack ends up in an upstream URL and in a file name.
FONTSTACK = r"^Noto Sans (Regular|Bold|Italic)$"
GLYPH_RANGE = r"^[0-9]{1,5}-[0-9]{1,5}$"
_GZIP_MAGIC = b"\x1f\x8b"


class UpstreamError(Exception):
    pass


class UpstreamNotFound(Exception):
    pass


@dataclass(frozen=True)
class Asset:
    body: bytes
    media_type: str

    @property
    def gzipped(self) -> bool:
        # No sidecar file: a protobuf tile, a PNG or a JSON document can not begin with these bytes.
        return self.body[:2] == _GZIP_MAGIC

    def plain(self) -> bytes:
        return gzip.decompress(self.body) if self.gzipped else self.body


def tile_in_pyramid(z: int, x: int, y: int) -> bool:
    return 0 <= z <= MAX_ZOOM and 0 <= x < 2**z and 0 <= y < 2**z


def glyph_range_ok(value: str) -> bool:
    start, _, end = value.partition("-")
    return (
        value.isascii()
        and start.isdigit()
        and end.isdigit()
        and int(start) % 256 == 0
        and int(end) == int(start) + 255
        and int(start) <= 65280
    )


def accepts_gzip(header: str | None) -> bool:
    for part in (header or "").split(","):
        coding, *params = (piece.strip().lower() for piece in part.split(";"))
        if coding not in ("gzip", "*"):
            continue
        for param in params:
            if param.startswith("q="):
                try:
                    return float(param[2:]) > 0
                except ValueError:
                    return False
        return True
    return False


class MapProxy:
    """Fetches map data from OpenFreeMap on behalf of members, with nothing of theirs attached."""

    def __init__(
        self,
        cache: DiskCache,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        upstream: str = UPSTREAM,
    ) -> None:
        self._cache = cache
        self._upstream = upstream
        self._client = httpx.AsyncClient(
            transport=transport,
            timeout=httpx.Timeout(10.0, connect=5.0),
            limits=httpx.Limits(max_connections=16, max_keepalive_connections=8),
            follow_redirects=False,
        )
        self._slots = asyncio.Semaphore(MAX_CONCURRENT_FETCHES)
        self._template: tuple[str, float] | None = None
        self._template_lock = asyncio.Lock()
        self._inflight: dict[str, asyncio.Task[Asset]] = {}

    @classmethod
    def from_settings(cls, settings: ApiSettings) -> "MapProxy":
        cache = DiskCache(
            settings.MAP_CACHE_DIR,
            ttl_s=settings.MAP_CACHE_TTL_S,
            max_bytes=settings.MAP_CACHE_MAX_MB * 1024 * 1024,
        )
        return cls(cache)

    async def aclose(self) -> None:
        await self._client.aclose()

    async def tile(self, z: int, x: int, y: int) -> Asset:
        async def url() -> str:
            template = await self._tile_template()
            return template.replace("{z}", str(z)).replace("{x}", str(x)).replace("{y}", str(y))

        # The label is logged: at high zoom x/y would pin a few km of a member's map in the logs.
        return await self._asset(f"tiles/{z}/{x}/{y}.pbf", url, TILE_MEDIA_TYPE, f"tile z={z}")

    async def glyphs(self, fontstack: str, glyph_range: str) -> Asset:
        async def url() -> str:
            return f"{self._upstream}/fonts/{fontstack}/{glyph_range}.pbf"

        return await self._asset(
            f"fonts/{fontstack}/{glyph_range}.pbf", url, GLYPH_MEDIA_TYPE, f"font {glyph_range}"
        )

    async def _asset(
        self, key: str, resolve_url: Callable[[], Awaitable[str]], media_type: str, label: str
    ) -> Asset:
        hit = await asyncio.to_thread(self._cache.read, key)
        if hit is not None and hit.fresh:
            return Asset(hit.body, media_type)
        # Members opening the same view miss on the same tiles together: one fetch serves them all.
        # It runs as its own task, so the first caller hanging up does not fail the others.
        task = self._inflight.get(key)
        if task is None:
            task = asyncio.ensure_future(self._refresh(key, resolve_url, media_type, label, hit))
            self._inflight[key] = task
            task.add_done_callback(lambda done: self._settle(key, done))
        return await asyncio.shield(task)

    def _settle(self, key: str, task: asyncio.Task[Asset]) -> None:
        if self._inflight.get(key) is task:
            del self._inflight[key]
        if not task.cancelled():
            task.exception()

    async def _refresh(
        self,
        key: str,
        resolve_url: Callable[[], Awaitable[str]],
        media_type: str,
        label: str,
        hit: CacheHit | None,
    ) -> Asset:
        try:
            body = await self._download(await resolve_url(), label)
        except UpstreamError:
            # Old bytes beat an error: the map data changes weekly, not by the minute.
            if hit is not None:
                return Asset(hit.body, media_type)
            logger.warning("map %s unavailable", label)
            raise
        await asyncio.to_thread(self._cache.write, key, body)
        return Asset(body, media_type)

    async def _tile_template(self) -> str:
        cached = self._template
        if cached is not None and cached[1] > time.monotonic():
            return cached[0]
        async with self._template_lock:
            cached = self._template
            if cached is not None and cached[1] > time.monotonic():
                return cached[0]
            try:
                body = await self._download(f"{self._upstream}/planet", "tilejson")
                template = self._read_template(body)
            except (UpstreamError, UpstreamNotFound):
                if cached is not None:
                    return cached[0]
                raise UpstreamError from None
            self._template = (template, time.monotonic() + TEMPLATE_TTL_S)
            return template

    def _read_template(self, body: bytes) -> str:
        try:
            if body[:2] == _GZIP_MAGIC:
                inflater = zlib.decompressobj(wbits=31)
                body = inflater.decompress(body, MAX_JSON_BYTES)
                if inflater.unconsumed_tail:
                    raise ValueError("tilejson too large")
            template = json.loads(body)["tiles"][0]
        except (ValueError, KeyError, IndexError, TypeError, zlib.error):
            logger.warning("map upstream tilejson unreadable")
            raise UpstreamError from None
        # What the TileJSON names is fetched next, so it has to stay on the upstream host.
        if (
            not isinstance(template, str)
            or not template.startswith(f"{self._upstream}/")
            or not template.endswith("/{z}/{x}/{y}.pbf")
            or template.count("{") != 3
        ):
            logger.warning("map upstream tilejson has an unexpected tile url")
            raise UpstreamError
        return template

    async def _download(self, url: str, label: str) -> bytes:
        # A fixed request: no cookies, no query string, nothing from the member who triggered it.
        headers = {"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"}
        try:
            async with self._slots, self._client.stream("GET", url, headers=headers) as response:
                if response.status_code == 404:
                    raise UpstreamNotFound
                if response.status_code != 200:
                    logger.warning("map upstream %s status=%s", label, response.status_code)
                    raise UpstreamError
                if response.headers.get("content-encoding", "identity").lower() not in (
                    "identity",
                    "gzip",
                ):
                    logger.warning("map upstream %s unsupported encoding", label)
                    raise UpstreamError
                chunks: list[bytes] = []
                size = 0
                async for chunk in response.aiter_raw():
                    size += len(chunk)
                    if size > MAX_BODY_BYTES:
                        logger.warning("map upstream %s too large", label)
                        raise UpstreamError
                    chunks.append(chunk)
        except httpx.HTTPError as exc:
            logger.warning("map upstream %s failed: %s", label, type(exc).__name__)
            raise UpstreamError from None
        return b"".join(chunks)
