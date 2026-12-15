"""POST /telegram/webhook: Telegram's updates, authenticated by the secret set at setWebhook."""

import hmac
import logging
from typing import Protocol

from aiogram import Dispatcher
from aiogram.types import Update
from fastapi import APIRouter, Request, Response, status
from pydantic import ValidationError

from app.bot.handlers import BotContext, build_dispatcher
from app.bot.runtime import ConfigurationError, make_bot
from app.db import get_sessionmaker
from app.settings import ApiSettings

logger = logging.getLogger(__name__)

SECRET_HEADER = "X-Telegram-Bot-Api-Secret-Token"
MAX_BODY_BYTES = 128 * 1024

router = APIRouter()


class UpdateSink(Protocol):
    async def feed(self, body: bytes) -> None: ...


class WebhookRuntime:
    def __init__(self, token: str, dispatcher: Dispatcher) -> None:
        self._token = token
        self._dispatcher = dispatcher

    @classmethod
    def from_app_state(cls, request: Request) -> "WebhookRuntime":
        settings: ApiSettings = request.app.state.settings
        token = settings.TELEGRAM_BOT_TOKEN
        if token is None or not token.get_secret_value() or not settings.WEBAPP_ORIGIN:
            raise ConfigurationError("TELEGRAM_BOT_TOKEN and WEBAPP_ORIGIN are required")
        ctx = BotContext(
            settings.WEBAPP_ORIGIN, request.app.state.membership_checker, get_sessionmaker()
        )
        return cls(token.get_secret_value(), build_dispatcher(ctx))

    async def feed(self, body: bytes) -> None:
        # One short-lived client per update: no session to close on shutdown, updates are rare.
        bot = make_bot(self._token)
        try:
            update = Update.model_validate_json(body, context={"bot": bot})
            await self._dispatcher.feed_update(bot, update)
        finally:
            await bot.session.close()


def _secret_matches(provided: str | None, expected: str) -> bool:
    return provided is not None and hmac.compare_digest(provided.encode(), expected.encode())


async def _read_body(request: Request) -> bytes | None:
    declared = request.headers.get("content-length")
    if declared is not None and (not declared.isdigit() or int(declared) > MAX_BODY_BYTES):
        return None
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > MAX_BODY_BYTES:
            return None
        chunks.append(chunk)
    return b"".join(chunks)


@router.post("/telegram/webhook", include_in_schema=False)
async def telegram_webhook(request: Request) -> Response:
    secret = request.app.state.settings.TELEGRAM_WEBHOOK_SECRET
    if secret is None or not _secret_matches(
        request.headers.get(SECRET_HEADER), secret.get_secret_value()
    ):
        return Response(status_code=status.HTTP_401_UNAUTHORIZED)
    body = await _read_body(request)
    if body is None:
        return Response(status_code=413)
    sink: UpdateSink | None = getattr(request.app.state, "bot_updates", None)
    try:
        if sink is None:
            sink = request.app.state.bot_updates = WebhookRuntime.from_app_state(request)
        await sink.feed(body)
    except ValidationError:
        return Response(status_code=status.HTTP_400_BAD_REQUEST)
    except Exception as exc:
        # Telegram redelivers on a non-2xx, which would repeat a /login that already ran.
        logger.error("webhook update failed: %s", type(exc).__name__)
    return Response(status_code=status.HTTP_200_OK)
