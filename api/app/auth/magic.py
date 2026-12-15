from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.auth.sessions import MAX_TOKEN_LEN, hash_token, new_token
from app.models import AppUser, LoginToken
from app.models.auth import LOGIN_PURPOSE_MAGIC

MAGIC_TTL = timedelta(minutes=5)
# The only post-login destination a link can name: a keyword the web app maps itself, never a URL.
MAGIC_NEXT_INSTALL = "install"
LOGIN_LIMIT = 3
LOGIN_WINDOW = timedelta(minutes=10)


@dataclass(frozen=True, slots=True)
class MagicThrottled:
    retry_after_s: float


def issue_magic_token(session: Session, user: AppUser) -> str:
    """Mint a single-use login link token; earlier unused ones die. Caller commits."""
    # Serialises concurrent issues for the same user so at most one token stays live.
    session.execute(select(AppUser.id).where(AppUser.id == user.id).with_for_update())
    session.execute(
        update(LoginToken)
        .where(
            LoginToken.user_id == user.id,
            LoginToken.purpose == LOGIN_PURPOSE_MAGIC,
            LoginToken.used_at.is_(None),
        )
        .values(used_at=func.now())
    )
    token = new_token()
    session.add(
        LoginToken(
            user_id=user.id,
            token_hash=hash_token(token),
            purpose=LOGIN_PURPOSE_MAGIC,
            expires_at=func.now() + MAGIC_TTL,
        )
    )
    session.flush()
    return token


def issue_limited_magic_token(session: Session, user: AppUser) -> str | MagicThrottled:
    """The one door every magic link goes through (bot /login and the Mini App install row).

    The limit counts the login_token rows themselves (they outlive use and expiry), so it holds
    across processes and restarts. Counting happens under the user row lock that
    issue_magic_token takes as well, so two concurrent requests cannot both squeeze in as the
    last one. Caller commits.
    """
    session.execute(select(AppUser.id).where(AppUser.id == user.id).with_for_update())
    db_now = session.scalar(select(func.now()))
    assert db_now is not None
    issued_at = list(
        session.scalars(
            select(LoginToken.created_at)
            .where(
                LoginToken.user_id == user.id,
                LoginToken.purpose == LOGIN_PURPOSE_MAGIC,
                LoginToken.created_at > db_now - LOGIN_WINDOW,
            )
            .order_by(LoginToken.created_at)
        )
    )
    if len(issued_at) >= LOGIN_LIMIT:
        # The slot that frees first is the one that makes room for a new link.
        frees_at = issued_at[len(issued_at) - LOGIN_LIMIT] + LOGIN_WINDOW
        return MagicThrottled(max(1.0, (frees_at - db_now).total_seconds()))
    return issue_magic_token(session, user)


def consume_magic_token(session: Session, token: str) -> int | None:
    """Atomically burn a live token; returns its user id. Caller commits."""
    if not token or len(token) > MAX_TOKEN_LEN:
        return None
    return session.execute(
        update(LoginToken)
        .where(
            LoginToken.token_hash == hash_token(token),
            LoginToken.purpose == LOGIN_PURPOSE_MAGIC,
            LoginToken.used_at.is_(None),
            LoginToken.expires_at > func.now(),
        )
        .values(used_at=func.now())
        .returning(LoginToken.user_id)
        .execution_options(synchronize_session=False)
    ).scalar_one_or_none()
