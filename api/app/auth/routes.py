import logging
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.deps import CurrentUser, authorize, client_ip, current_identity
from app.auth.identity import Identity, unauthorized
from app.auth.magic import (
    MAGIC_NEXT_INSTALL,
    MagicThrottled,
    consume_magic_token,
    issue_limited_magic_token,
)
from app.auth.sessions import (
    MAX_TOKEN_LEN,
    check_origin,
    clear_session_cookies,
    cookie_names,
    create_session,
    enforce_csrf,
    find_active_session,
    revoke_all_sessions,
    revoke_excess_sessions,
    revoke_session,
    set_session_cookies,
)
from app.auth.telegram import InitDataError, validate_widget_data
from app.bot.texts import magic_url
from app.db import get_session
from app.models import AppUser, WebSession
from app.security.rate_limit import TokenBucketLimiter, retry_after_header
from app.settings import ApiSettings

logger = logging.getLogger(__name__)

LOGIN_RATE_CAPACITY = 10
LOGIN_RATE_PER_S = 60

router = APIRouter()

DbSession = Annotated[Session, Depends(get_session)]


def new_login_limiter() -> TokenBucketLimiter:
    return TokenBucketLimiter(capacity=LOGIN_RATE_CAPACITY, per_seconds=LOGIN_RATE_PER_S)


def login_guard(request: Request) -> None:
    # Runs before body validation, so malformed and failed attempts are throttled too.
    limiter: TokenBucketLimiter = request.app.state.login_limiter
    wait_s = limiter.acquire(("login", client_ip(request)))
    if wait_s > 0:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too Many Requests",
            headers={"Retry-After": retry_after_header(wait_s)},
        )
    # Login CSRF: a foreign page must not be able to plant its own account in the browser.
    check_origin(request, request.app.state.settings)


class MagicLogin(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=1, max_length=MAX_TOKEN_LEN)


class LoginResult(BaseModel):
    id: int
    username: str | None
    first_name: str | None


class MagicLink(BaseModel):
    url: str


class SessionInfo(BaseModel):
    created_at: datetime
    last_seen_at: datetime
    user_agent: str | None
    current: bool


def _start_session(request: Request, response: Response, db: Session, user: AppUser) -> LoginResult:
    settings: ApiSettings = request.app.state.settings
    previous = find_active_session(db, request.cookies.get(cookie_names(settings).session))
    if previous is not None:
        revoke_session(db, previous.id)
    issued = create_session(db, user.id, settings, request.headers.get("user-agent"))
    revoke_excess_sessions(db, user.id)
    db.commit()
    set_session_cookies(response, settings, issued)
    return LoginResult(id=user.id, username=user.username, first_name=user.first_name)


@router.get("/me/whoami")
def whoami(user: CurrentUser) -> dict[str, object]:
    return {"id": user.id, "username": user.username, "is_member": user.is_member}


@router.post("/auth/telegram-widget", dependencies=[Depends(login_guard)])
def telegram_widget_login(
    request: Request,
    response: Response,
    db: DbSession,
    fields: Annotated[dict[str, StrictInt | StrictStr], Body()],
) -> LoginResult:
    settings: ApiSettings = request.app.state.settings
    token = settings.TELEGRAM_BOT_TOKEN
    if token is None or not token.get_secret_value():
        raise unauthorized()
    try:
        profile = validate_widget_data(
            fields, token.get_secret_value(), max_age_s=settings.WIDGET_MAX_AGE_S
        )
    except InitDataError as exc:
        logger.info("widget auth rejected: %s", exc.reason.value)
        raise unauthorized() from None
    user = authorize(request, db, Identity(telegram_id=profile.id, profile=profile))
    return _start_session(request, response, db, user)


@router.post("/auth/magic", dependencies=[Depends(login_guard)])
def magic_login(
    request: Request, response: Response, db: DbSession, body: MagicLogin
) -> LoginResult:
    user_id = consume_magic_token(db, body.token)
    db.commit()
    if user_id is None:
        logger.info("magic link rejected")
        raise unauthorized()
    telegram_id = db.scalars(select(AppUser.telegram_id).where(AppUser.id == user_id)).one()
    user = authorize(request, db, Identity(telegram_id=telegram_id))
    return _start_session(request, response, db, user)


@router.post("/auth/magic-link")
def issue_magic_link(request: Request, db: DbSession, user: CurrentUser) -> MagicLink:
    # Hands an already signed-in user (Mini App or browser) a login link for the system browser,
    # so the Home Screen app that gets installed from it opens the site and not Telegram.
    origin = request.app.state.settings.WEBAPP_ORIGIN
    if not origin:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="Service Unavailable")
    issued = issue_limited_magic_token(db, user)
    db.commit()
    if isinstance(issued, MagicThrottled):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too Many Requests",
            headers={"Retry-After": retry_after_header(issued.retry_after_s)},
        )
    return MagicLink(url=f"{magic_url(origin, issued)}&next={MAGIC_NEXT_INSTALL}")


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, db: DbSession) -> None:
    settings: ApiSettings = request.app.state.settings
    web_session = find_active_session(db, request.cookies.get(cookie_names(settings).session))
    if web_session is not None:
        enforce_csrf(request, settings, web_session)
        revoke_session(db, web_session.id)
        db.commit()
    clear_session_cookies(response, settings)


@router.post("/auth/logout-all", status_code=status.HTTP_204_NO_CONTENT)
def logout_all(request: Request, response: Response, db: DbSession, user: CurrentUser) -> None:
    revoke_all_sessions(db, user.id)
    db.commit()
    clear_session_cookies(response, request.app.state.settings)


@router.get("/auth/sessions")
def list_sessions(
    db: DbSession,
    user: CurrentUser,
    identity: Annotated[Identity, Depends(current_identity)],
) -> list[SessionInfo]:
    rows = db.scalars(
        select(WebSession)
        .where(
            WebSession.user_id == user.id,
            WebSession.revoked_at.is_(None),
            WebSession.expires_at > func.now(),
        )
        .order_by(WebSession.last_seen_at.desc(), WebSession.id.desc())
    ).all()
    return [
        SessionInfo(
            created_at=row.created_at,
            last_seen_at=row.last_seen_at,
            user_agent=row.user_agent,
            current=row.id == identity.session_id,
        )
        for row in rows
    ]
