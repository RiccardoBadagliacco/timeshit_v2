import hashlib
import hmac
import re
import secrets
from dataclasses import dataclass
from datetime import timedelta

from fastapi import Request, Response
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.auth.identity import Identity, forbidden, unauthorized
from app.models import AppUser, WebSession
from app.models.auth import USER_AGENT_MAX_LEN
from app.settings import ApiSettings

CSRF_HEADER = "X-CSRF-Token"
UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
LAST_SEEN_RESOLUTION = timedelta(minutes=5)
MAX_ACTIVE_SESSIONS = 10
MAX_TOKEN_LEN = 128
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(raw: str) -> bytes:
    return hashlib.sha256(raw.encode()).digest()


def _plausible(raw: str | None) -> bool:
    return bool(raw) and len(raw) <= MAX_TOKEN_LEN


@dataclass(frozen=True)
class CookieNames:
    session: str
    csrf: str


def cookie_names(settings: ApiSettings) -> CookieNames:
    # Browsers drop __Host- cookies that lack Secure, so plain-http dev gets unprefixed names.
    prefix = "__Host-" if settings.COOKIE_SECURE else ""
    return CookieNames(session=f"{prefix}pl_session", csrf=f"{prefix}pl_csrf")


@dataclass(frozen=True)
class IssuedSession:
    session_id: int
    token: str
    csrf_token: str

    def __repr__(self) -> str:
        return f"IssuedSession(session_id={self.session_id})"


def _clean_user_agent(user_agent: str | None) -> str | None:
    if not user_agent:
        return None
    cleaned = _CONTROL_RE.sub("", user_agent)[:USER_AGENT_MAX_LEN]
    return cleaned or None


def create_session(
    db: Session, user_id: int, settings: ApiSettings, user_agent: str | None
) -> IssuedSession:
    token, csrf_token = new_token(), new_token()
    row = WebSession(
        user_id=user_id,
        token_hash=hash_token(token),
        csrf_hash=hash_token(csrf_token),
        expires_at=func.now() + timedelta(seconds=settings.SESSION_TTL_S),
        user_agent=_clean_user_agent(user_agent),
    )
    db.add(row)
    db.flush()
    return IssuedSession(session_id=row.id, token=token, csrf_token=csrf_token)


def find_active_session(db: Session, raw_token: str | None) -> WebSession | None:
    if not _plausible(raw_token):
        return None
    return db.scalars(
        select(WebSession).where(
            WebSession.token_hash == hash_token(raw_token),
            WebSession.revoked_at.is_(None),
            WebSession.expires_at > func.now(),
        )
    ).one_or_none()


def revoke_session(db: Session, session_id: int) -> None:
    db.execute(
        update(WebSession)
        .where(WebSession.id == session_id, WebSession.revoked_at.is_(None))
        .values(revoked_at=func.now())
    )


def revoke_excess_sessions(db: Session, user_id: int, keep: int = MAX_ACTIVE_SESSIONS) -> None:
    """Keep only the `keep` newest active sessions of a user (ids grow with creation time)."""
    oldest = (
        select(WebSession.id)
        .where(
            WebSession.user_id == user_id,
            WebSession.revoked_at.is_(None),
            WebSession.expires_at > func.now(),
        )
        .order_by(WebSession.id.desc())
        .offset(keep)
    )
    db.execute(update(WebSession).where(WebSession.id.in_(oldest)).values(revoked_at=func.now()))


def revoke_all_sessions(db: Session, user_id: int) -> None:
    db.execute(
        update(WebSession)
        .where(WebSession.user_id == user_id, WebSession.revoked_at.is_(None))
        .values(revoked_at=func.now())
    )


def check_origin(request: Request, settings: ApiSettings) -> None:
    origin = request.headers.get("origin")
    if not settings.WEBAPP_ORIGIN or origin != settings.WEBAPP_ORIGIN:
        raise forbidden()


def enforce_csrf(request: Request, settings: ApiSettings, web_session: WebSession) -> None:
    if request.method not in UNSAFE_METHODS:
        return
    check_origin(request, settings)
    header = request.headers.get(CSRF_HEADER)
    cookie = request.cookies.get(cookie_names(settings).csrf)
    if not _plausible(header) or not _plausible(cookie):
        raise forbidden()
    header_ok = hmac.compare_digest(header.encode(), cookie.encode())
    hash_ok = hmac.compare_digest(hash_token(header), web_session.csrf_hash)
    if not (header_ok and hash_ok):
        raise forbidden()


def touch_session(db: Session, session_id: int) -> None:
    """Refresh last_seen_at (at most every LAST_SEEN_RESOLUTION) and commit right away.

    Runs after the membership check: the row lock of the UPDATE must not be held while Telegram
    is being asked.
    """
    touched = db.execute(
        update(WebSession)
        .where(
            WebSession.id == session_id,
            WebSession.revoked_at.is_(None),
            WebSession.last_seen_at < func.now() - LAST_SEEN_RESOLUTION,
        )
        .values(last_seen_at=func.now())
    )
    if touched.rowcount:
        db.commit()


def session_resolver(request: Request, settings: ApiSettings, db: Session) -> Identity | None:
    raw = request.cookies.get(cookie_names(settings).session)
    if raw is None:
        return None
    web_session = find_active_session(db, raw)
    if web_session is None:
        raise unauthorized()
    enforce_csrf(request, settings, web_session)
    telegram_id = db.scalars(
        select(AppUser.telegram_id).where(AppUser.id == web_session.user_id)
    ).one()
    return Identity(telegram_id=telegram_id, session_id=web_session.id)


def set_session_cookies(response: Response, settings: ApiSettings, issued: IssuedSession) -> None:
    names = cookie_names(settings)
    common = {
        "max_age": settings.SESSION_TTL_S,
        "path": "/",
        "secure": settings.COOKIE_SECURE,
        "samesite": "lax",
    }
    response.set_cookie(names.session, issued.token, httponly=True, **common)
    response.set_cookie(names.csrf, issued.csrf_token, httponly=False, **common)


def clear_session_cookies(response: Response, settings: ApiSettings) -> None:
    names = cookie_names(settings)
    for name, httponly in ((names.session, True), (names.csrf, False)):
        response.delete_cookie(
            name, path="/", secure=settings.COOKIE_SECURE, httponly=httponly, samesite="lax"
        )
