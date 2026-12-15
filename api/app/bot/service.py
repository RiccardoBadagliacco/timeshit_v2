"""Synchronous DB side of the private-chat commands (run in a worker thread by the handlers)."""

from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.auth.magic import issue_magic_token
from app.models import AppUser, LoginToken
from app.models.auth import LOGIN_PURPOSE_MAGIC

LOGIN_LIMIT = 3
LOGIN_WINDOW = timedelta(minutes=10)


@dataclass(frozen=True, slots=True)
class LoginIssued:
    token: str


@dataclass(frozen=True, slots=True)
class LoginThrottled:
    retry_after_s: float


def issue_login_link(
    session: Session, *, telegram_id: int, first_name: str | None, username: str | None
) -> LoginIssued | LoginThrottled:
    """Mint a magic token for a user already verified as a group member; commits.

    The limit counts the login_token rows themselves (they outlive use and expiry), so it holds
    across bot processes and restarts. Counting happens under the user row lock that
    issue_magic_token takes as well, so two concurrent /login cannot both squeeze in as the last.
    """
    session.execute(
        pg_insert(AppUser)
        .values(telegram_id=telegram_id, username=username, first_name=first_name)
        .on_conflict_do_nothing(index_elements=["telegram_id"])
    )
    user = session.scalars(
        select(AppUser).where(AppUser.telegram_id == telegram_id).with_for_update()
    ).one()
    user.username = username
    user.first_name = first_name
    user.is_member = True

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
        session.commit()
        # The slot that frees first is the one that makes room for a new link.
        frees_at = issued_at[len(issued_at) - LOGIN_LIMIT] + LOGIN_WINDOW
        return LoginThrottled(max(1.0, (frees_at - db_now).total_seconds()))

    token = issue_magic_token(session, user)
    session.commit()
    return LoginIssued(token)
