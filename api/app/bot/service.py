"""Synchronous DB side of the private-chat commands (run in a worker thread by the handlers)."""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.auth.magic import MagicThrottled, issue_limited_magic_token
from app.models import AppUser


@dataclass(frozen=True, slots=True)
class LoginIssued:
    token: str


@dataclass(frozen=True, slots=True)
class LoginThrottled:
    retry_after_s: float


def issue_login_link(
    session: Session, *, telegram_id: int, first_name: str | None, username: str | None
) -> LoginIssued | LoginThrottled:
    """Mint a magic token for a user already verified as a group member; commits."""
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

    issued = issue_limited_magic_token(session, user)
    session.commit()
    if isinstance(issued, MagicThrottled):
        return LoginThrottled(issued.retry_after_s)
    return LoginIssued(issued)
