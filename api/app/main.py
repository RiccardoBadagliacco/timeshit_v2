import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from app.auth.deps import DEV_AUTH_HEADER, build_resolvers
from app.auth.membership import MembershipChecker, TelegramMembershipChecker
from app.auth.routes import new_login_limiter
from app.auth.routes import router as auth_router
from app.auth.sessions import CSRF_HEADER
from app.db import get_sessionmaker
from app.oscar.runtime import OscarRuntime
from app.oscar.show import make_loader
from app.routes.achievements import router as achievements_router
from app.routes.arena import router as arena_router
from app.routes.bulletin import router as bulletin_router
from app.routes.config import router as config_router
from app.routes.entries import router as entries_router
from app.routes.feed import router as feed_router
from app.routes.geo import router as geo_router
from app.routes.maps import router as maps_router
from app.routes.me import router as me_router
from app.routes.oscar import router as oscar_router
from app.routes.reminders import router as reminders_router
from app.routes.seasons import router as seasons_router
from app.routes.stats import router as stats_router
from app.routes.wall import router as wall_router
from app.routes.wrapped import router as wrapped_router
from app.security import access_log
from app.security.headers import SecurityHeadersMiddleware
from app.security.rate_limit import TokenBucketLimiter
from app.services.map_proxy import MapProxy
from app.settings import ApiSettings, get_api_settings

logger = logging.getLogger(__name__)

DEV_FRONTEND_ORIGIN = "http://localhost:3000"
DOCS_PATHS = frozenset({"/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json"})


class ConfigError(RuntimeError):
    pass


def _is_origin(value: str, *, require_https: bool) -> bool:
    try:
        parts = urlsplit(value)
        parts.port  # noqa: B018 - raises on a malformed port
    except ValueError:
        return False
    if parts.scheme not in ({"https"} if require_https else {"https", "http"}):
        return False
    return bool(parts.hostname) and value == f"{parts.scheme}://{parts.netloc}"


def validate_config(settings: ApiSettings) -> None:
    """Refuse to boot on unsafe config. Messages name fields only, never values."""
    if settings.WEBAPP_ORIGIN and not _is_origin(
        settings.WEBAPP_ORIGIN, require_https=not settings.is_dev
    ):
        raise ConfigError("WEBAPP_ORIGIN must be a bare origin (https in production)")
    if settings.is_dev:
        return
    if settings.DEV_AUTH_TELEGRAM_ID is not None:
        raise ConfigError("DEV_AUTH_TELEGRAM_ID must not be set outside ENV=dev")
    if not settings.COOKIE_SECURE:
        raise ConfigError("COOKIE_SECURE=false is only allowed with ENV=dev")
    token = settings.TELEGRAM_BOT_TOKEN
    missing = [
        name
        for name, ok in (
            ("TELEGRAM_BOT_TOKEN", token is not None and bool(token.get_secret_value())),
            ("TELEGRAM_GROUP_CHAT_ID", settings.TELEGRAM_GROUP_CHAT_ID is not None),
            ("WEBAPP_ORIGIN", bool(settings.WEBAPP_ORIGIN)),
        )
        if not ok
    ]
    if missing:
        raise ConfigError(f"missing required settings: {', '.join(missing)}")


def _default_membership_checker(settings: ApiSettings) -> MembershipChecker | None:
    token = settings.TELEGRAM_BOT_TOKEN
    if token is None or not token.get_secret_value() or settings.TELEGRAM_GROUP_CHAT_ID is None:
        return None
    return TelegramMembershipChecker(token.get_secret_value(), settings.TELEGRAM_GROUP_CHAT_ID)


def create_app(
    settings: ApiSettings | None = None,
    *,
    membership_checker: MembershipChecker | None = None,
) -> FastAPI:
    settings = settings or get_api_settings()
    validate_config(settings)
    access_log.install()
    checker = membership_checker or _default_membership_checker(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        close = getattr(checker, "close", None)
        if callable(close):
            close()
        await app.state.map_proxy.aclose()

    docs = {} if settings.is_dev else {"docs_url": None, "redoc_url": None, "openapi_url": None}
    app = FastAPI(title="Timeshit API", lifespan=lifespan, **docs)
    app.state.settings = settings
    app.state.membership_checker = checker
    app.state.auth_resolvers = build_resolvers(settings)
    app.state.write_limiter = TokenBucketLimiter(capacity=30, per_seconds=60)
    app.state.login_limiter = new_login_limiter()
    app.state.map_proxy = MapProxy.from_settings(settings)
    app.state.map_limiter = TokenBucketLimiter(capacity=settings.MAP_RATE_PER_MIN, per_seconds=60)
    # The style names the public address of this API: Caddy strips the prefix before it gets here.
    prefix = "" if settings.MAP_PUBLIC_PREFIX == "/" else settings.MAP_PUBLIC_PREFIX
    app.state.map_public_base = f"{settings.WEBAPP_ORIGIN or DEV_FRONTEND_ORIGIN}{prefix}"

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception) -> JSONResponse:
        logger.error("unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
        # Starlette serves this outside the middleware stack, so the headers are set here.
        return JSONResponse(
            {"detail": "Internal Server Error"},
            status_code=500,
            headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
        )

    origins = [o for o in (settings.WEBAPP_ORIGIN,) if o]
    allow_headers = ["Authorization", "Content-Type", "Idempotency-Key", CSRF_HEADER]
    if settings.is_dev:
        origins.append(DEV_FRONTEND_ORIGIN)
        allow_headers.append(DEV_AUTH_HEADER)
    app.state.oscar = OscarRuntime(
        allowed_origins=frozenset(origins),
        loader=make_loader(lambda: get_sessionmaker()()),
    )
    app.add_middleware(
        SecurityHeadersMiddleware,
        hsts=not settings.is_dev,
        csp_exempt_paths=DOCS_PATHS if settings.is_dev else frozenset(),
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=allow_headers,
        max_age=600,
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    # Uptime monitors (UptimeRobot) probe with HEAD by default; kept out of the contract.
    @app.head("/health", include_in_schema=False)
    def health_head() -> Response:
        return Response(status_code=200)

    app.include_router(auth_router)
    app.include_router(seasons_router)
    app.include_router(me_router)
    app.include_router(config_router)
    app.include_router(achievements_router)
    app.include_router(entries_router)
    app.include_router(arena_router)
    app.include_router(wrapped_router)
    app.include_router(geo_router)
    app.include_router(maps_router)
    app.include_router(feed_router)
    app.include_router(bulletin_router)
    app.include_router(reminders_router)
    app.include_router(wall_router)
    app.include_router(stats_router)
    app.include_router(oscar_router)
    if settings.TELEGRAM_WEBHOOK_SECRET is not None:
        from app.bot.webhook import router as telegram_webhook_router

        app.include_router(telegram_webhook_router)
    return app


app = create_app()
