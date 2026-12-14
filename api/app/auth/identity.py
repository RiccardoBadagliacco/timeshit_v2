from collections.abc import Callable
from dataclasses import dataclass

from fastapi import HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.telegram import TelegramUser
from app.settings import ApiSettings


@dataclass(frozen=True)
class Identity:
    telegram_id: int
    profile: TelegramUser | None = None
    trusted_member: bool = False
    session_id: int | None = None


AuthResolver = Callable[[Request, ApiSettings, Session], Identity | None]


def unauthorized() -> HTTPException:
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "tma"},
    )


def forbidden() -> HTTPException:
    return HTTPException(status.HTTP_403_FORBIDDEN, detail="Forbidden")
