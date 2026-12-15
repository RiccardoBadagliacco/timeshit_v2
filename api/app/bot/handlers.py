"""Private-chat commands. Group messages never reach a handler: nothing is registered for them."""

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass

from aiogram import Dispatcher, Router
from aiogram.enums import ChatType
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, User
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.auth.membership import MembershipChecker
from app.bot import texts
from app.bot.service import LoginIssued, LoginThrottled, issue_login_link
from app.models import AppUser, ReminderPref

logger = logging.getLogger(__name__)

UPDATE_TYPES = ["message"]


@dataclass(frozen=True)
class BotContext:
    origin: str
    membership: MembershipChecker | None
    sessions: Callable[[], Session]

    async def is_member(self, telegram_id: int) -> bool | None:
        """Fail closed: no checker, or an unreachable Telegram, is None and never means yes."""
        if self.membership is None:
            return None
        return await asyncio.to_thread(self.membership.is_member, telegram_id)

    async def issue_login(self, user: User) -> LoginIssued | LoginThrottled:
        return await asyncio.to_thread(self._issue_login, user)

    async def clear_dm_block(self, telegram_id: int) -> None:
        await asyncio.to_thread(self._clear_dm_block, telegram_id)

    def _clear_dm_block(self, telegram_id: int) -> None:
        with self.sessions() as session:
            session.execute(
                update(ReminderPref)
                .where(
                    ReminderPref.user_id
                    == select(AppUser.id)
                    .where(AppUser.telegram_id == telegram_id)
                    .scalar_subquery(),
                    ReminderPref.dm_blocked_at.is_not(None),
                )
                .values(dm_blocked_at=None)
            )
            session.commit()

    def _issue_login(self, user: User) -> LoginIssued | LoginThrottled:
        with self.sessions() as session:
            return issue_login_link(
                session,
                telegram_id=user.id,
                first_name=user.first_name,
                username=user.username,
            )


def _private_human(message: Message) -> bool:
    return (
        message.chat.type == ChatType.PRIVATE
        and message.from_user is not None
        and not message.from_user.is_bot
    )


async def _require_member(message: Message, ctx: BotContext) -> User | None:
    user = message.from_user
    assert user is not None
    member = await ctx.is_member(user.id)
    if member is True:
        return user
    await message.answer(texts.RESERVED if member is False else texts.UNVERIFIED)
    return None


async def _open_app(message: Message, ctx: BotContext, *, reopens_dms: bool = False) -> None:
    user = await _require_member(message, ctx)
    if user is None:
        return
    if reopens_dms:
        # A refused DM stays refused until the user starts the bot again: this is that moment.
        try:
            await ctx.clear_dm_block(user.id)
        except Exception as exc:
            logger.error("clearing the dm block failed: %s", type(exc).__name__)
    await message.answer(
        texts.welcome(user.first_name), reply_markup=texts.app_keyboard(ctx.origin)
    )


async def _start(message: Message, ctx: BotContext) -> None:
    await _open_app(message, ctx, reopens_dms=True)


async def _app(message: Message, ctx: BotContext) -> None:
    await _open_app(message, ctx)


async def _login(message: Message, ctx: BotContext) -> None:
    user = await _require_member(message, ctx)
    if user is None:
        return
    try:
        result = await ctx.issue_login(user)
    except Exception as exc:
        logger.error("login link failed: %s", type(exc).__name__)
        await message.answer(texts.FAILED)
        return
    if isinstance(result, LoginThrottled):
        logger.info("login link throttled")
        await message.answer(texts.throttled(result.retry_after_s))
        return
    await message.answer(
        texts.LOGIN_READY,
        reply_markup=texts.login_keyboard(ctx.origin, result.token),
        protect_content=True,
    )
    logger.info("login link issued")


async def _help(message: Message, ctx: BotContext) -> None:
    if await _require_member(message, ctx) is not None:
        await message.answer(texts.HELP)


def build_router() -> Router:
    router = Router(name="private")
    router.message.filter(_private_human)
    router.message.register(_start, CommandStart())
    router.message.register(_app, Command("app"))
    router.message.register(_login, Command("login"))
    router.message.register(_help)
    return router


def build_dispatcher(ctx: BotContext) -> Dispatcher:
    dp = Dispatcher()
    dp["ctx"] = ctx
    dp.include_router(build_router())
    return dp
