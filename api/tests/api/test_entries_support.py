"""Shared helpers of the entries API tests (a plain module: tests/api has no conftest of ours)."""

import datetime as dt
import threading
from collections.abc import Callable, Iterator
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.db import get_session
from app.main import create_app
from app.models import AppUser
from app.services.entries import get_now
from tests.auth.helpers import FakeChecker, make_init_data, make_settings, tma

UTC = dt.UTC
BODY: dict[str, Any] = {"consistency": "normale", "size": "media", "location": "lavoro"}


class Clock:
    def __init__(self, now: dt.datetime) -> None:
        self.now = now

    def __call__(self) -> dt.datetime:
        return self.now


class Actor:
    """A signed-in user driving the API through a TestClient."""

    def __init__(self, client: TestClient, telegram_id: int, user_id: int | None = None) -> None:
        self.client = client
        self.telegram_id = telegram_id
        self.user_id = user_id

    @property
    def headers(self) -> dict[str, str]:
        user = {"id": self.telegram_id, "first_name": f"Tester{self.telegram_id}"}
        return tma(make_init_data(user=user))

    def post(self, body: dict[str, Any] | None = None, key: str | None = None, **extra: Any):
        headers = self.headers | ({"Idempotency-Key": key} if key else {})
        return self.client.post(
            "/entries", json={**(BODY if body is None else body), **extra}, headers=headers
        )

    def delete(self, entry_id: int | str):
        return self.client.delete(f"/entries/{entry_id}", headers=self.headers)

    def get(self, path: str):
        return self.client.get(path, headers=self.headers)


def build_app(session_source: Callable[[], Iterator[Session]], clock: Clock) -> FastAPI:
    app = create_app(make_settings(), membership_checker=FakeChecker(True))
    app.dependency_overrides[get_session] = session_source
    app.dependency_overrides[get_now] = clock
    return app


def shared_session_source(session: Session) -> Callable[[], Session]:
    return lambda: session


def per_request_sessions(engine: Engine) -> Callable[[], Iterator[Session]]:
    def source() -> Iterator[Session]:
        with Session(engine, expire_on_commit=False) as session:
            yield session

    return source


def add_member(session: Session, telegram_id: int) -> int:
    user = AppUser(telegram_id=telegram_id, is_member=True)
    session.add(user)
    session.flush()
    return user.id


def rendezvous(parties: int, timeout: float = 15.0) -> Callable[[], None]:
    barrier = threading.Barrier(parties)
    return lambda: barrier.wait(timeout)
