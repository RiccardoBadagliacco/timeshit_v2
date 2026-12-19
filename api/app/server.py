"""One origin for everything: the static site, the API under /api and, optionally, the bot.

    uvicorn app.server:create_server --factory

`/api/*` reaches the API with the prefix removed (what Caddy does elsewhere), so its routes and
OpenAPI contract stay prefix-free; every other path is the static export (`STATIC_DIR`).
Run ONE worker: with RUN_BOT_IN_PROCESS each worker would start its own outbox dispatcher and
scheduler. Both are safe to duplicate (SKIP LOCKED, advisory locks), but it is wasted work.
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Mount
from starlette.types import ASGIApp, Receive, Scope, Send
from starlette.websockets import WebSocketClose

from app.bot.runtime import run_in_process
from app.main import ConfigError, create_app
from app.security.headers import SecurityHeadersMiddleware
from app.settings import Settings, get_settings
from app.static_site import CspPolicies, StaticSiteError, build_static_site

logger = logging.getLogger(__name__)

API_PREFIX = "/api"


class SingleOrigin:
    def __init__(self, api: ASGIApp, site: ASGIApp) -> None:
        self.api = api
        self.site = site

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = scope["path"]
        if path == API_PREFIX or path.startswith(API_PREFIX + "/"):
            stripped = path[len(API_PREFIX) :] or "/"
            scope = {
                **scope,
                "path": stripped,
                "raw_path": scope.get("raw_path", b"")[len(API_PREFIX) :] or b"/",
            }
            await self.api(scope, receive, send)
        elif scope["type"] == "websocket":
            # The site is plain HTTP: a socket anywhere else is refused, not handed to StaticFiles.
            await WebSocketClose(code=1008)(scope, receive, send)
        else:
            await self.site(scope, receive, send)


def _build_site(settings: Settings) -> ASGIApp:
    hsts = not settings.is_dev
    if settings.STATIC_DIR is None:
        return SecurityHeadersMiddleware(PlainTextResponse("Not Found", status_code=404), hsts=hsts)
    directory = Path(settings.STATIC_DIR)
    if not directory.is_dir():
        raise ConfigError("STATIC_DIR must be an existing directory")
    if settings.STATIC_CSP_FILE is None:
        raise ConfigError("STATIC_CSP_FILE is required with STATIC_DIR")
    try:
        policies = CspPolicies.load(Path(settings.STATIC_CSP_FILE))
    except StaticSiteError as exc:
        raise ConfigError(f"STATIC_CSP_FILE {exc}") from None
    return build_static_site(directory, policies, hsts=hsts)


def create_server(settings: Settings | None = None) -> Starlette:
    settings = settings or get_settings()
    api: FastAPI = create_app(settings)
    site = _build_site(settings)

    @asynccontextmanager
    async def lifespan(_: Starlette) -> AsyncIterator[None]:
        async with api.router.lifespan_context(api):
            if not settings.RUN_BOT_IN_PROCESS:
                yield
                return
            async with run_in_process(settings):
                yield

    app = Starlette(routes=[Mount("/", app=SingleOrigin(api, site))], lifespan=lifespan)
    app.state.api = api
    return app
