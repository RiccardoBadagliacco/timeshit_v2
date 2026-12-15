import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram import Dispatcher

from app.bot import runtime
from app.bot.__main__ import main
from app.bot.handlers import UPDATE_TYPES
from app.settings import Settings
from tests.auth.helpers import FAKE_TOKEN, GROUP_ID, ORIGIN

SECRET = "test-webhook-secret_0123456789"
URL = "https://timeshit.example/telegram/webhook"


def settings(**overrides: object) -> Settings:
    base: dict[str, object] = {
        "ENV": "production",
        "DATABASE_URL": "postgresql+psycopg://u:p@localhost/db",
        "TELEGRAM_BOT_TOKEN": FAKE_TOKEN,
        "TELEGRAM_GROUP_CHAT_ID": GROUP_ID,
        "WEBAPP_ORIGIN": ORIGIN,
    }
    return Settings(_env_file=None, **(base | overrides))


@pytest.fixture
def fake_bot(monkeypatch):
    bot = SimpleNamespace(
        set_webhook=AsyncMock(),
        delete_webhook=AsyncMock(),
        session=SimpleNamespace(close=AsyncMock()),
    )
    monkeypatch.setattr(runtime, "make_bot", lambda token: bot)
    monkeypatch.setattr(runtime, "get_sessionmaker", lambda: MagicMock())
    return bot


@pytest.fixture
def outbox_runs(monkeypatch):
    run = AsyncMock()
    monkeypatch.setattr(runtime, "_run_outbox_until_stopped", run)
    return run


def test_polling_is_the_default_in_dev_and_webhook_everywhere_else():
    assert runtime.default_mode(settings(ENV="dev")) == "polling"
    assert runtime.default_mode(settings(ENV="production")) == "webhook"
    assert runtime.default_mode(settings(ENV="staging")) == "webhook"


def test_missing_settings_are_named_without_their_values():
    with pytest.raises(runtime.ConfigurationError) as exc:
        runtime.load_config(settings(TELEGRAM_BOT_TOKEN=None, WEBAPP_ORIGIN=None))
    assert "TELEGRAM_BOT_TOKEN" in str(exc.value) and "WEBAPP_ORIGIN" in str(exc.value)
    assert "TELEGRAM_GROUP_CHAT_ID" not in str(exc.value)


def test_the_bot_token_is_never_part_of_the_config_repr_or_errors():
    assert FAKE_TOKEN not in repr(settings())


def test_dispatch_mode_runs_only_the_outbox(fake_bot, outbox_runs):
    asyncio.run(runtime.run("dispatch", settings()))
    outbox_runs.assert_awaited_once()
    fake_bot.set_webhook.assert_not_awaited()
    fake_bot.delete_webhook.assert_not_awaited()
    fake_bot.session.close.assert_awaited_once()


def test_webhook_mode_registers_the_webhook_with_its_secret_and_runs_the_outbox(
    fake_bot, outbox_runs
):
    asyncio.run(
        runtime.run(
            "webhook",
            settings(TELEGRAM_WEBHOOK_SECRET=SECRET, TELEGRAM_WEBHOOK_URL=URL),
        )
    )
    fake_bot.set_webhook.assert_awaited_once()
    args, kwargs = fake_bot.set_webhook.await_args
    assert args == (URL,)
    assert kwargs["secret_token"] == SECRET and kwargs["allowed_updates"] == UPDATE_TYPES
    outbox_runs.assert_awaited_once()


@pytest.mark.parametrize(
    "extra",
    [{}, {"TELEGRAM_WEBHOOK_SECRET": SECRET}, {"TELEGRAM_WEBHOOK_URL": URL}],
)
def test_webhook_mode_needs_both_the_secret_and_the_url(fake_bot, outbox_runs, extra):
    with pytest.raises(runtime.ConfigurationError, match="TELEGRAM_WEBHOOK"):
        asyncio.run(runtime.run("webhook", settings(**extra)))
    fake_bot.set_webhook.assert_not_awaited()


def test_polling_mode_drops_a_stale_webhook_then_polls_next_to_the_outbox(fake_bot, monkeypatch):
    polled = AsyncMock()
    monkeypatch.setattr(Dispatcher, "start_polling", polled)
    monkeypatch.setattr(runtime, "TelegramMembershipChecker", lambda *a, **k: MagicMock())
    outbox = AsyncMock()
    monkeypatch.setattr(runtime.OutboxDispatcher, "run_forever", outbox)

    asyncio.run(runtime.run("polling", settings(ENV="dev")))

    fake_bot.delete_webhook.assert_awaited_once_with(drop_pending_updates=False)
    polled.assert_awaited_once()
    assert polled.await_args.kwargs["allowed_updates"] == UPDATE_TYPES
    outbox.assert_awaited_once()


def test_the_cli_exits_with_2_on_a_configuration_error(monkeypatch, caplog):
    monkeypatch.setattr("app.bot.__main__.get_settings", lambda: settings())
    assert main(["webhook"]) == 2
    assert "TELEGRAM_WEBHOOK_SECRET" in caplog.text
    assert SECRET not in caplog.text
