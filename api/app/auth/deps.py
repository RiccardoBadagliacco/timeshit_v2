import logging
from collections.abc import Sequence
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.auth.identity import AuthResolver, Identity, forbidden, unauthorized
from app.auth.membership import MembershipChecker
from app.auth.sessions import revoke_all_sessions, session_resolver, touch_session
from app.auth.telegram import InitDataError, validate_init_data
from app.db import get_session
from app.models import AppUser
from app.security.rate_limit import TokenBucketLimiter, retry_after_header
from app.settings import ApiSettings

logger = logging.getLogger(__name__)

DEV_AUTH_HEADER = "X-Dev-Auth"


def tma_resolver(request: Request, settings: ApiSettings, db: Session) -> Identity | None:
    header = request.headers.get("authorization")
    if header is None:
        return None
    scheme, _, credentials = header.partition(" ")
    if scheme.lower() != "tma":
        return None
    token = settings.TELEGRAM_BOT_TOKEN
    credentials = credentials.strip()
    if token is None or not token.get_secret_value() or not credentials:
        raise unauthorized()
    try:
        data = validate_init_data(
            credentials, token.get_secret_value(), max_age_s=settings.AUTH_MAX_AGE_S
        )
    except InitDataError as exc:
        logger.info("tma auth rejected: %s", exc.reason.value)
        raise unauthorized() from None
    return Identity(telegram_id=data.user.id, profile=data.user)


def dev_resolver(request: Request, settings: ApiSettings, db: Session) -> Identity | None:
    if not settings.is_dev or settings.DEV_AUTH_TELEGRAM_ID is None:
        return None
    if request.headers.get(DEV_AUTH_HEADER) != "1":
        return None
    return Identity(telegram_id=settings.DEV_AUTH_TELEGRAM_ID, trusted_member=True)


def build_resolvers(settings: ApiSettings) -> list[AuthResolver]:
    # Order matters: an explicit tma header wins, so Mini App calls never touch cookies/CSRF.
    resolvers: list[AuthResolver] = [tma_resolver, session_resolver]
    if settings.is_dev and settings.DEV_AUTH_TELEGRAM_ID is not None:
        resolvers.append(dev_resolver)
    return resolvers


def _resolve(request: Request, settings: ApiSettings, session: Session) -> Identity:
    resolvers: Sequence[AuthResolver] = request.app.state.auth_resolvers
    for resolver in resolvers:
        identity = resolver(request, settings, session)
        if identity is not None:
            return identity
    raise unauthorized()


def _upsert_user(session: Session, identity: Identity) -> AppUser:
    profile = identity.profile
    values: dict[str, object] = {"telegram_id": identity.telegram_id}
    if profile is not None:
        values |= {
            "username": profile.username,
            "first_name": profile.first_name,
            "photo_url": profile.photo_url,
        }
    session.execute(
        pg_insert(AppUser).values(**values).on_conflict_do_nothing(index_elements=["telegram_id"])
    )
    user = session.scalars(select(AppUser).where(AppUser.telegram_id == identity.telegram_id)).one()
    if profile is not None:
        user.username = profile.username
        user.first_name = profile.first_name
        user.photo_url = profile.photo_url
    return user


def authorize(request: Request, session: Session, identity: Identity) -> AppUser:
    """Group-membership gate shared by every login path; commits before raising."""
    # Asked before touching the DB so a slow Telegram never holds row locks.
    if identity.trusted_member:
        member: bool | None = True
    else:
        checker: MembershipChecker | None = request.app.state.membership_checker
        member = checker.is_member(identity.telegram_id) if checker is not None else None

    if member is True:
        user = _upsert_user(session, identity)
    else:
        # Privacy: outsiders are never persisted; only known rows get demoted.
        user = session.scalars(
            select(AppUser).where(AppUser.telegram_id == identity.telegram_id)
        ).one_or_none()
        if user is None:
            raise forbidden()
    if member is not None:
        user.is_member = member
    if member is False:
        revoke_all_sessions(session, user.id)
    session.commit()

    if not user.is_member:
        raise forbidden()
    return user


def current_user(request: Request, session: Annotated[Session, Depends(get_session)]) -> AppUser:
    settings: ApiSettings = request.app.state.settings
    identity = _resolve(request, settings, session)
    request.state.identity = identity
    user = authorize(request, session, identity)
    if identity.session_id is not None:
        touch_session(session, identity.session_id)
    return user


CurrentUser = Annotated[AppUser, Depends(current_user)]


def is_admin(request: Request, user: AppUser) -> bool:
    settings: ApiSettings = request.app.state.settings
    return user.telegram_id in settings.ADMIN_TELEGRAM_IDS


def admin_user(request: Request, user: CurrentUser) -> AppUser:
    # Not 403: an admin-only route must look exactly like one that does not exist.
    if not is_admin(request, user):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not Found")
    return user


AdminUser = Annotated[AppUser, Depends(admin_user)]


def current_identity(request: Request, _: CurrentUser) -> Identity:
    return request.state.identity


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def rate_limit_write(request: Request, user: CurrentUser) -> None:
    limiter: TokenBucketLimiter = request.app.state.write_limiter
    wait_s = limiter.acquire((user.id, client_ip(request)))
    if wait_s > 0:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too Many Requests",
            headers={"Retry-After": retry_after_header(wait_s)},
        )
