import datetime as dt
import logging
from collections.abc import Callable, Iterator
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.bot.dispatcher import DispatcherConfig, OutboxDispatcher
from app.models import AppUser
from app.schemas.entries import EntryCreate
from app.services import entries as svc
from tests.models.conftest import scratch_db  # noqa: F401
from tests.reminder_support import opted_in
from tests.services.dbsupport import migrated_scratch_db

UTC = dt.UTC
NOW = dt.datetime(2027, 3, 10, 10, 0, tzinfo=UTC)
GROUP_ID = -1001234567890


class Clock:
    def __init__(self, now: dt.datetime = NOW) -> None:
        self.now = now

    def __call__(self) -> dt.datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += dt.timedelta(seconds=seconds)


class FakeBot:
    """Stands in for aiogram's Bot: records sends and deletes, raises what the test queued."""

    def __init__(self) -> None:
        self.sent: list[SimpleNamespace] = []
        self.deleted: list[tuple[int, int]] = []
        self.send_errors: list[Exception] = []
        self.delete_errors: list[Exception] = []
        self.calls = 0
        self._next_id = 500

    async def send_message(self, chat_id: int, text: str, **kwargs: Any) -> SimpleNamespace:
        self.calls += 1
        if self.send_errors:
            raise self.send_errors.pop(0)
        self._next_id += 1
        record = SimpleNamespace(
            chat_id=chat_id,
            text=text,
            message_id=self._next_id,
            parse_mode=kwargs.get("parse_mode"),
            reply_markup=kwargs.get("reply_markup"),
        )
        self.sent.append(record)
        return record

    async def delete_message(self, chat_id: int, message_id: int) -> bool:
        if self.delete_errors:
            raise self.delete_errors.pop(0)
        self.deleted.append((chat_id, message_id))
        return True


@pytest.fixture(scope="session")
def bot_engine(engine: Engine) -> Iterator[Engine]:
    with migrated_scratch_db(engine) as eng:
        yield eng


@pytest.fixture
def sessions(bot_engine: Engine) -> Iterator[Callable[[], Session]]:
    """Committing sessions on a shared database, emptied before every test."""
    with bot_engine.begin() as conn:
        conn.execute(text("TRUNCATE app_user, outbox, bot_message RESTART IDENTITY CASCADE"))
    yield sessionmaker(bind=bot_engine, expire_on_commit=False)


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def fake_bot() -> FakeBot:
    return FakeBot()


@pytest.fixture
def make_dispatcher(
    sessions: Callable[[], Session], clock: Clock
) -> Callable[..., OutboxDispatcher]:
    def _make(bot: Any, **overrides: Any) -> OutboxDispatcher:
        return OutboxDispatcher(
            bot, sessions, DispatcherConfig(chat_id=GROUP_ID, **overrides), clock=clock
        )

    return _make


def add_user(
    sessions: Callable[[], Session],
    telegram_id: int = 4242,
    first_name: str | None = "Mario",
    username: str | None = "mario",
    reminders: bool = True,
) -> int:
    with sessions() as session:
        user = AppUser(
            telegram_id=telegram_id, first_name=first_name, username=username, is_member=True
        )
        session.add(user)
        session.flush()
        if reminders:
            session.add(opted_in(user.id))
        session.commit()
        return user.id


def add_entry(
    sessions: Callable[[], Session], user_id: int, now: dt.datetime = NOW, **fields: Any
) -> int:
    data = {"consistency": "normale", "size": "media", "location": "lavoro"} | fields
    with sessions() as session:
        with svc.write_transaction(session):
            created = svc.create_entry(session, user_id, EntryCreate(**data), now)
        return created.entry.id


def remove_entry(
    sessions: Callable[[], Session], user_id: int, entry_id: int, now: dt.datetime = NOW
) -> None:
    with sessions() as session, svc.write_transaction(session):
        svc.delete_entry(session, user_id, entry_id, now)


@pytest.fixture
def loud_logs(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture):
    # alembic's fileConfig (run by the migrated databases) disables loggers that already exist.
    for name in list(logging.root.manager.loggerDict):
        if name.startswith("app.bot"):
            monkeypatch.setattr(logging.getLogger(name), "disabled", False)
    caplog.set_level(logging.DEBUG)
    return caplog
