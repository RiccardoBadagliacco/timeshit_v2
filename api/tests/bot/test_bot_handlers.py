import asyncio
import datetime as dt
from collections.abc import AsyncGenerator, Callable
from typing import Any

import pytest
from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.methods import SendMessage, TelegramMethod
from aiogram.types import Chat, Message, Update, User
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.magic import consume_magic_token
from app.bot import service, texts
from app.bot.handlers import BotContext, build_dispatcher
from app.models import AppUser, LoginToken
from tests.auth.helpers import FAKE_TOKEN, GROUP_ID, ORIGIN, FakeChecker
from tests.bot.conftest import NOW

ME = 4242


class RecordingSession(BaseSession):
    def __init__(self) -> None:
        super().__init__()
        self.requests: list[TelegramMethod[Any]] = []

    async def close(self) -> None:
        pass

    async def make_request(self, bot: Bot, method: TelegramMethod[Any], timeout: int | None = None):
        self.requests.append(method)
        assert isinstance(method, SendMessage)
        chat_id = method.chat_id
        return Message(
            message_id=len(self.requests), date=NOW, chat=Chat(id=int(chat_id), type="private")
        )

    async def stream_content(self, *args: Any, **kwargs: Any) -> AsyncGenerator[bytes, None]:
        yield b""


class Harness:
    def __init__(self, sessions: Callable[[], Session], member: bool | None) -> None:
        self.recorder = RecordingSession()
        self.bot = Bot(FAKE_TOKEN, session=self.recorder)
        self.checker = FakeChecker(member)
        self.ctx = BotContext(ORIGIN, self.checker, sessions)
        self.dp = build_dispatcher(self.ctx)

    def send(
        self,
        text: str,
        *,
        chat_type: str = "private",
        chat_id: int | None = None,
        user_id: int = ME,
        first_name: str = "Mario",
        is_bot: bool = False,
    ) -> list[SendMessage]:
        update = Update(
            update_id=1,
            message=Message(
                message_id=1,
                date=NOW,
                chat=Chat(id=user_id if chat_id is None else chat_id, type=chat_type),
                from_user=User(id=user_id, is_bot=is_bot, first_name=first_name, username="mario"),
                text=text,
            ),
        )
        before = len(self.recorder.requests)
        asyncio.run(self.dp.feed_update(self.bot, update))
        return self.recorder.requests[before:]


@pytest.fixture
def member(sessions) -> Harness:
    return Harness(sessions, True)


def users(sessions) -> int:
    with sessions() as session:
        return session.scalar(select(func.count()).select_from(AppUser))


def tokens(sessions) -> int:
    with sessions() as session:
        return session.scalar(select(func.count()).select_from(LoginToken))


def button(reply: SendMessage):
    return reply.reply_markup.inline_keyboard[0][0]


def link_token(reply: SendMessage) -> str:
    url = button(reply).url
    prefix = f"{ORIGIN}/auth/magic/#t="
    assert url.startswith(prefix)
    return url[len(prefix) :]


@pytest.mark.parametrize("command", ["/start", "/app", "/start ref123"])
def test_a_member_gets_a_welcome_and_the_mini_app_button(member, command):
    [reply] = member.send(command)
    assert reply.chat_id == ME
    assert reply.text.startswith("Ciao Mario!")
    assert button(reply).web_app.url == f"{ORIGIN}/wc/"
    assert button(reply).url is None
    assert member.checker.calls == [ME]


def test_the_welcome_escapes_the_first_name(member):
    [reply] = member.send("/start", first_name="<b>Mallory</b> & co")
    assert "&lt;b&gt;Mallory&lt;/b&gt; &amp; co" in reply.text and "<b>" not in reply.text


@pytest.mark.parametrize("command", ["/start", "/app"])
def test_a_non_member_gets_no_button_and_leaves_no_trace(sessions, command):
    harness = Harness(sessions, False)
    [reply] = harness.send(command)
    assert reply.text == "Questo bot è riservato al gruppo."
    assert reply.reply_markup is None
    assert users(sessions) == 0


@pytest.mark.parametrize("command", ["/start", "/app", "/login"])
def test_an_unverifiable_membership_fails_closed(sessions, command):
    harness = Harness(sessions, None)
    [reply] = harness.send(command)
    assert reply.text == texts.UNVERIFIED and reply.reply_markup is None
    assert users(sessions) == 0 and tokens(sessions) == 0


def test_without_a_checker_nobody_is_a_member(sessions):
    harness = Harness(sessions, True)
    harness.ctx = BotContext(ORIGIN, None, sessions)
    harness.dp = build_dispatcher(harness.ctx)
    [reply] = harness.send("/login")
    assert reply.text == texts.UNVERIFIED and tokens(sessions) == 0


def test_login_sends_a_single_use_link_button_for_members(member, sessions):
    [reply] = member.send("/login")

    token = link_token(reply)
    assert reply.protect_content is True
    assert "5 minuti" in reply.text and "una sola volta" in reply.text
    assert token not in reply.text
    with sessions() as session:
        user = session.scalars(select(AppUser)).one()
        assert (user.telegram_id, user.first_name, user.username, user.is_member) == (
            ME,
            "Mario",
            "mario",
            True,
        )
        assert consume_magic_token(session, token) == user.id
        assert consume_magic_token(session, token) is None


def test_login_reuses_an_existing_user_and_refreshes_the_profile(member, sessions):
    with sessions() as session:
        session.add(AppUser(telegram_id=ME, first_name="Vecchio", is_member=False))
        session.commit()
    member.send("/login", first_name="Nuovo")
    assert users(sessions) == 1
    with sessions() as session:
        user = session.scalars(select(AppUser)).one()
        assert user.first_name == "Nuovo" and user.is_member is True


def test_login_for_a_non_member_issues_nothing(sessions):
    harness = Harness(sessions, False)
    [reply] = harness.send("/login")
    assert reply.text == "Questo bot è riservato al gruppo." and reply.reply_markup is None
    assert tokens(sessions) == 0 and users(sessions) == 0


def test_login_is_limited_to_three_links_per_ten_minutes(member, sessions):
    replies = [member.send("/login")[0] for _ in range(4)]

    assert [r.reply_markup is not None for r in replies] == [True, True, True, False]
    assert "Troppi link" in replies[3].text and "minut" in replies[3].text
    assert tokens(sessions) == 3
    other = member.send("/login", user_id=7, first_name="Luigi")
    assert other[0].reply_markup is not None and tokens(sessions) == 4


def test_login_works_again_once_the_oldest_link_leaves_the_window(member, sessions):
    for _ in range(3):
        member.send("/login")
    assert member.send("/login")[0].reply_markup is None
    with sessions() as session:
        oldest = session.scalars(select(LoginToken).order_by(LoginToken.id)).first()
        oldest.created_at = oldest.created_at - dt.timedelta(minutes=11)
        oldest.expires_at = oldest.created_at + dt.timedelta(minutes=5)
        session.commit()
    assert member.send("/login")[0].reply_markup is not None


def test_the_throttle_message_tells_when_the_next_link_is_possible(sessions):
    with sessions() as session:
        for _ in range(3):
            result = service.issue_login_link(
                session, telegram_id=ME, first_name="M", username=None
            )
            assert isinstance(result, service.LoginIssued)
        again = service.issue_login_link(session, telegram_id=ME, first_name="M", username=None)
    assert isinstance(again, service.LoginThrottled)
    assert 590 <= again.retry_after_s <= 600
    assert (
        texts.throttled(again.retry_after_s) == "Troppi link in poco tempo. Riprova tra 10 minuti."
    )
    assert texts.throttled(1) == "Troppi link in poco tempo. Riprova tra 1 minuto."


def test_a_database_failure_answers_politely_and_issues_nothing(sessions, loud_logs):
    def broken() -> Session:
        raise RuntimeError("db down: password=hunter2")

    harness = Harness(broken, True)
    [reply] = harness.send("/login")
    assert reply.text == texts.FAILED and reply.reply_markup is None
    assert "RuntimeError" in loud_logs.text and "hunter2" not in loud_logs.text


def test_logs_never_hold_the_token_or_the_link(member, loud_logs):
    [reply] = member.send("/login")
    token = link_token(reply)
    assert token not in loud_logs.text and "magic" not in loud_logs.text


def telegram_id_leaks(caplog: pytest.LogCaptureFixture, telegram_id: int) -> list[str]:
    needle = str(telegram_id)
    return [
        r.getMessage()
        for r in caplog.records
        if needle in r.getMessage() or any(needle in str(a) for a in (r.args or ()))
    ]


@pytest.mark.parametrize("scenario", ["issued", "throttled", "failed", "non_member", "unverified"])
def test_the_telegram_id_never_reaches_a_log_record(sessions, loud_logs, scenario):
    telegram_id = 987_654_321
    if scenario == "failed":

        def broken() -> Session:
            raise RuntimeError("db down")

        harness = Harness(broken, True)
    else:
        harness = Harness(sessions, {"non_member": False, "unverified": None}.get(scenario, True))
    sends = 4 if scenario == "throttled" else 1
    for _ in range(sends):
        harness.send("/login", user_id=telegram_id)
    harness.send("/help", user_id=telegram_id)
    if scenario in {"issued", "throttled", "failed"}:
        assert loud_logs.records
    assert telegram_id_leaks(loud_logs, telegram_id) == []


@pytest.mark.parametrize("text", ["ciao", "/foo", "/help", "/login_please", "💩"])
def test_anything_else_gets_the_help_message(member, text):
    [reply] = member.send(text)
    assert reply.text == texts.HELP and reply.reply_markup is None
    assert "/login" in reply.text and "/app" in reply.text


@pytest.mark.parametrize("text", ["ciao", "/foo", "/help", "/login_please", "💩"])
@pytest.mark.parametrize(
    ("verdict", "expected"), [(False, texts.RESERVED), (None, texts.UNVERIFIED)]
)
def test_the_catch_all_gives_help_to_members_only(sessions, text, verdict, expected):
    harness = Harness(sessions, verdict)
    [reply] = harness.send(text)
    assert reply.text == expected and reply.reply_markup is None
    assert reply.text != texts.HELP and "/login" not in reply.text
    assert users(sessions) == 0 and tokens(sessions) == 0


@pytest.mark.parametrize(
    ("chat_type", "chat_id"),
    [
        ("group", GROUP_ID),
        ("supergroup", GROUP_ID),
        ("supergroup", -1009999999999),
        ("channel", -1008888888888),
    ],
)
@pytest.mark.parametrize("text", ["/start", "/login", "/app", "ciao", "/start@timeshit_dev_bot"])
def test_nothing_is_answered_outside_private_chats(sessions, chat_type, chat_id, text):
    harness = Harness(sessions, True)
    assert harness.send(text, chat_type=chat_type, chat_id=chat_id) == []
    assert harness.checker.calls == [] and tokens(sessions) == 0


def test_messages_from_bots_are_ignored(member):
    assert member.send("/start", is_bot=True) == []


def test_updates_that_are_not_new_messages_are_ignored(member):
    edited = Message(
        message_id=1,
        date=NOW,
        chat=Chat(id=ME, type="private"),
        from_user=User(id=ME, is_bot=False, first_name="Mario"),
        text="/login",
    )
    asyncio.run(member.dp.feed_update(member.bot, Update(update_id=2, edited_message=edited)))
    assert member.recorder.requests == [] and member.checker.calls == []
