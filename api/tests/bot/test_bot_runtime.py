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
        "SCHEDULER_ENABLED": False,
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


class FakeScheduler:
    def __init__(self) -> None:
        self.events: list[str] = []

    def start(self) -> None:
        self.events.append("start")

    def shutdown(self, wait: bool = True) -> None:
        self.events.append(f"shutdown wait={wait}")


@pytest.fixture
def scheduler(monkeypatch):
    fake, built = FakeScheduler(), []

    def build(sessions):
        built.append(sessions)
        return fake

    monkeypatch.setattr(runtime, "build_scheduler", build)
    fake.built = built
    return fake


def test_the_scheduler_is_off_unless_enabled_in_every_mode(fake_bot, outbox_runs, scheduler):
    asyncio.run(runtime.run("dispatch", settings(SCHEDULER_ENABLED=False)))
    assert scheduler.built == [] and scheduler.events == []


@pytest.mark.parametrize("mode", ["dispatch", "webhook"])
def test_the_scheduler_runs_beside_the_outbox_and_stops_with_it(
    fake_bot, outbox_runs, scheduler, mode
):
    during: list[list[str]] = []
    outbox_runs.side_effect = lambda *a: during.append(list(scheduler.events))

    asyncio.run(
        runtime.run(
            mode,
            settings(
                SCHEDULER_ENABLED=True, TELEGRAM_WEBHOOK_SECRET=SECRET, TELEGRAM_WEBHOOK_URL=URL
            ),
        )
    )

    assert len(scheduler.built) == 1
    assert during == [["start"]]
    assert scheduler.events == ["start", "shutdown wait=False"]
    fake_bot.session.close.assert_awaited_once()


def test_the_scheduler_also_runs_in_polling_mode(fake_bot, scheduler, monkeypatch):
    monkeypatch.setattr(Dispatcher, "start_polling", AsyncMock())
    monkeypatch.setattr(runtime, "TelegramMembershipChecker", lambda *a, **k: MagicMock())
    monkeypatch.setattr(runtime.OutboxDispatcher, "run_forever", AsyncMock())

    asyncio.run(runtime.run("polling", settings(ENV="dev", SCHEDULER_ENABLED=True)))

    assert scheduler.events == ["start", "shutdown wait=False"]


def test_the_scheduler_stops_when_the_bot_crashes(fake_bot, outbox_runs, scheduler):
    outbox_runs.side_effect = RuntimeError("down")
    with pytest.raises(RuntimeError):
        asyncio.run(runtime.run("dispatch", settings(SCHEDULER_ENABLED=True)))
    assert scheduler.events == ["start", "shutdown wait=False"]
    fake_bot.session.close.assert_awaited_once()


def test_a_configuration_error_starts_no_scheduler(fake_bot, outbox_runs, scheduler):
    with pytest.raises(runtime.ConfigurationError):
        asyncio.run(runtime.run("webhook", settings(SCHEDULER_ENABLED=True)))
    assert scheduler.built == [] and scheduler.events == []


def test_the_real_scheduler_starts_in_the_running_loop_with_the_four_jobs(fake_bot, monkeypatch):
    seen: dict[str, object] = {}
    real_build = runtime.build_scheduler

    def build(sessions):
        seen["scheduler"] = real_build(sessions)
        return seen["scheduler"]

    async def outbox(_):
        seen["running"] = seen["scheduler"].running
        seen["jobs"] = {j.id for j in seen["scheduler"].get_jobs()}

    monkeypatch.setattr(runtime, "build_scheduler", build)
    monkeypatch.setattr(runtime, "_run_outbox_until_stopped", outbox)

    asyncio.run(runtime.run("dispatch", settings(SCHEDULER_ENABLED=True)))

    assert seen["running"] is True
    assert seen["jobs"] == {"golden_hour", "water", "sunday_bulletin", "challenge_rollover"}


def test_the_outbox_is_given_the_mini_app_origin_for_the_golden_hour_button(fake_bot):
    config = runtime.load_config(settings())
    outbox = runtime._outbox(fake_bot, config, settings())
    assert outbox._cfg.origin == ORIGIN
