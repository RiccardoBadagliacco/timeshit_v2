import asyncio
import contextlib
import logging
import signal
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Literal

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode

from app.auth.membership import TelegramMembershipChecker
from app.bot.dispatcher import REQUEST_TIMEOUT_S, DispatcherConfig, OutboxDispatcher
from app.bot.handlers import UPDATE_TYPES, BotContext, build_dispatcher
from app.bot.scheduler import build_scheduler
from app.db import get_sessionmaker
from app.settings import Settings

logger = logging.getLogger(__name__)

Mode = Literal["polling", "webhook", "dispatch"]


class ConfigurationError(RuntimeError):
    pass


def make_bot(token: str) -> Bot:
    return Bot(
        token,
        session=AiohttpSession(timeout=REQUEST_TIMEOUT_S),
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )


@dataclass(frozen=True)
class BotConfig:
    token: str
    group_chat_id: int
    origin: str


def load_config(settings: Settings) -> BotConfig:
    token = settings.TELEGRAM_BOT_TOKEN
    missing = [
        name
        for name, ok in (
            ("TELEGRAM_BOT_TOKEN", token is not None and bool(token.get_secret_value())),
            ("TELEGRAM_GROUP_CHAT_ID", settings.TELEGRAM_GROUP_CHAT_ID is not None),
            ("WEBAPP_ORIGIN", bool(settings.WEBAPP_ORIGIN)),
        )
        if not ok
    ]
    if missing:
        raise ConfigurationError(f"missing required settings: {', '.join(missing)}")
    assert token is not None
    assert settings.TELEGRAM_GROUP_CHAT_ID is not None
    assert settings.WEBAPP_ORIGIN is not None
    return BotConfig(
        token.get_secret_value(), settings.TELEGRAM_GROUP_CHAT_ID, settings.WEBAPP_ORIGIN
    )


def default_mode(settings: Settings) -> Mode:
    return "polling" if settings.is_dev else "webhook"


def _outbox(bot: Bot, config: BotConfig, settings: Settings) -> OutboxDispatcher:
    return OutboxDispatcher(
        bot,
        get_sessionmaker(),
        DispatcherConfig(
            chat_id=config.group_chat_id,
            batch_size=settings.BOT_OUTBOX_BATCH_SIZE,
            max_attempts=settings.BOT_OUTBOX_MAX_ATTEMPTS,
            poll_interval_s=settings.BOT_OUTBOX_POLL_INTERVAL_S,
            origin=config.origin,
            entry_feed=settings.GROUP_ENTRY_FEED,
        ),
    )


def _stop_on_signals(stop: asyncio.Event) -> None:
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)


async def _run_outbox_until_stopped(outbox: OutboxDispatcher) -> None:
    stop = asyncio.Event()
    _stop_on_signals(stop)
    await outbox.run_forever(stop)


def _require_webhook_settings(settings: Settings) -> None:
    if settings.TELEGRAM_WEBHOOK_SECRET is None or settings.TELEGRAM_WEBHOOK_URL is None:
        raise ConfigurationError(
            "missing required settings: TELEGRAM_WEBHOOK_SECRET, TELEGRAM_WEBHOOK_URL"
        )


@contextlib.asynccontextmanager
async def _scheduler_and_session(bot: Bot, settings: Settings) -> AsyncIterator[None]:
    scheduler = build_scheduler(get_sessionmaker()) if settings.SCHEDULER_ENABLED else None
    try:
        if scheduler is not None:
            scheduler.start()
            logger.info("scheduler started")
        yield
    finally:
        if scheduler is not None:
            scheduler.shutdown(wait=False)
        await bot.session.close()


async def run(mode: Mode, settings: Settings) -> None:
    config = load_config(settings)
    if mode == "webhook":
        _require_webhook_settings(settings)
    bot = make_bot(config.token)
    outbox = _outbox(bot, config, settings)
    async with _scheduler_and_session(bot, settings):
        if mode == "dispatch":
            logger.info("outbox dispatcher started")
            await _run_outbox_until_stopped(outbox)
        elif mode == "webhook":
            await _run_webhook(bot, settings, outbox)
        else:
            await _run_polling(bot, config, settings, outbox)


@contextlib.asynccontextmanager
async def run_in_process(settings: Settings) -> AsyncIterator[None]:
    """The webhook bot, its outbox dispatcher and the scheduler, for as long as the caller lives.

    Meant for the API's own lifespan: uvicorn owns SIGINT/SIGTERM, so no signal handler is
    installed here and leaving the context is what stops everything.
    """
    config = load_config(settings)
    _require_webhook_settings(settings)
    bot = make_bot(config.token)
    outbox = _outbox(bot, config, settings)
    async with _scheduler_and_session(bot, settings):
        await _register_webhook(bot, settings)
        stop = asyncio.Event()
        task = asyncio.create_task(outbox.run_forever(stop))
        logger.info("webhook registered, outbox dispatcher started")
        try:
            yield
        finally:
            stop.set()
            await task


async def _register_webhook(bot: Bot, settings: Settings) -> None:
    assert settings.TELEGRAM_WEBHOOK_SECRET is not None and settings.TELEGRAM_WEBHOOK_URL
    await bot.set_webhook(
        settings.TELEGRAM_WEBHOOK_URL,
        secret_token=settings.TELEGRAM_WEBHOOK_SECRET.get_secret_value(),
        allowed_updates=UPDATE_TYPES,
        max_connections=10,
    )


async def _run_webhook(bot: Bot, settings: Settings, outbox: OutboxDispatcher) -> None:
    await _register_webhook(bot, settings)
    logger.info("webhook registered, outbox dispatcher started")
    await _run_outbox_until_stopped(outbox)


async def _run_polling(
    bot: Bot, config: BotConfig, settings: Settings, outbox: OutboxDispatcher
) -> None:
    # A registered webhook makes getUpdates fail with a conflict.
    await bot.delete_webhook(drop_pending_updates=False)
    checker = TelegramMembershipChecker(config.token, config.group_chat_id)
    ctx = BotContext(config.origin, checker, get_sessionmaker())
    dp = build_dispatcher(ctx)
    stop = asyncio.Event()
    task = asyncio.create_task(outbox.run_forever(stop))
    logger.info("polling started, outbox dispatcher started")
    try:
        await dp.start_polling(bot, allowed_updates=UPDATE_TYPES, close_bot_session=False)
    finally:
        stop.set()
        await task
        checker.close()
