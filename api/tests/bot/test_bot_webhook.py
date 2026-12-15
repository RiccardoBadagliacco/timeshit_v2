import hmac
import json
import logging

import pytest
from aiogram import Bot
from fastapi.testclient import TestClient

from app.bot import webhook
from app.bot.handlers import BotContext, build_dispatcher
from app.main import create_app
from tests.auth.helpers import FAKE_TOKEN, ORIGIN, FakeChecker, make_settings
from tests.bot.test_bot_handlers import RecordingSession

SECRET = "test-webhook-secret_0123456789"
HEADERS = {webhook.SECRET_HEADER: SECRET}
UPDATE = {
    "update_id": 10,
    "message": {
        "message_id": 1,
        "date": 1_800_000_000,
        "chat": {"id": 4242, "type": "private"},
        "from": {"id": 4242, "is_bot": False, "first_name": "Mario"},
        "text": "/start",
    },
}


class Sink:
    def __init__(self, error: Exception | None = None) -> None:
        self.bodies: list[bytes] = []
        self.error = error

    async def feed(self, body: bytes) -> None:
        self.bodies.append(body)
        if self.error is not None:
            raise self.error


def build(sink: Sink | None = None, **settings: object) -> tuple[TestClient, Sink]:
    sink = sink or Sink()
    app = create_app(
        make_settings(TELEGRAM_WEBHOOK_SECRET=SECRET, **settings),
        membership_checker=FakeChecker(True),
    )
    app.state.bot_updates = sink
    return TestClient(app), sink


def test_the_route_exists_only_when_a_secret_is_configured():
    without = TestClient(create_app(make_settings(), membership_checker=FakeChecker(True)))
    assert without.post("/telegram/webhook", json=UPDATE, headers=HEADERS).status_code == 404

    client, _ = build()
    assert client.post("/telegram/webhook", json=UPDATE, headers=HEADERS).status_code == 200


def test_the_route_is_not_in_the_openapi_schema():
    app = create_app(
        make_settings(ENV="dev", COOKIE_SECURE=False, TELEGRAM_WEBHOOK_SECRET=SECRET),
        membership_checker=FakeChecker(True),
    )
    app.state.bot_updates = Sink()
    client = TestClient(app)
    assert client.post("/telegram/webhook", json=UPDATE, headers=HEADERS).status_code == 200
    assert "/telegram/webhook" not in client.get("/openapi.json").json()["paths"]


def test_the_secret_header_is_compared_in_constant_time(monkeypatch):
    seen: list[tuple[bytes, bytes]] = []
    real = hmac.compare_digest

    def spy(a, b):
        seen.append((a, b))
        return real(a, b)

    monkeypatch.setattr(webhook.hmac, "compare_digest", spy)
    client, _ = build()
    client.post("/telegram/webhook", json=UPDATE, headers=HEADERS)
    assert seen == [(SECRET.encode(), SECRET.encode())]


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {webhook.SECRET_HEADER: ""},
        {webhook.SECRET_HEADER: SECRET[:-1]},
        {webhook.SECRET_HEADER: SECRET + "x"},
        {webhook.SECRET_HEADER: SECRET.upper()},
        {webhook.SECRET_HEADER: "wrong-secret-value-0123456789"},
        {"X-Other": SECRET},
    ],
)
def test_a_wrong_or_missing_secret_is_rejected_before_anything_runs(headers):
    client, sink = build()
    response = client.post("/telegram/webhook", json=UPDATE, headers=headers)
    assert response.status_code == 401
    assert sink.bodies == []


def test_a_non_ascii_secret_header_is_a_plain_401():
    client, sink = build()
    response = client.post(
        "/telegram/webhook", json=UPDATE, headers={webhook.SECRET_HEADER.lower(): "caffè".encode()}
    )
    assert response.status_code == 401 and sink.bodies == []


def test_an_authentic_update_is_handed_over_untouched():
    client, sink = build()
    response = client.post("/telegram/webhook", content=json.dumps(UPDATE), headers=HEADERS)
    assert response.status_code == 200
    assert [json.loads(b) for b in sink.bodies] == [UPDATE]


def test_only_post_is_accepted():
    client, _ = build()
    assert client.get("/telegram/webhook", headers=HEADERS).status_code == 405


def test_an_oversized_body_is_refused_by_its_declared_length():
    client, sink = build()
    blob = "x" * (webhook.MAX_BODY_BYTES + 1)
    response = client.post("/telegram/webhook", content=blob, headers=HEADERS)
    assert response.status_code == 413 and sink.bodies == []


def test_an_oversized_chunked_body_is_refused_too():
    client, sink = build()

    def chunks():
        for _ in range(webhook.MAX_BODY_BYTES // 1024 + 2):
            yield b"x" * 1024

    response = client.post("/telegram/webhook", content=chunks(), headers=HEADERS)
    assert response.status_code == 413 and sink.bodies == []


def test_the_secret_is_checked_before_the_body_is_read():
    client, sink = build()
    blob = "x" * (webhook.MAX_BODY_BYTES * 2)
    assert client.post("/telegram/webhook", content=blob).status_code == 401
    assert sink.bodies == []


def test_a_failing_handler_still_answers_200_and_logs_only_the_class(monkeypatch):
    client, sink = build(Sink(RuntimeError("boom with user text")))
    records: list[logging.LogRecord] = []
    handler = logging.Handler()
    handler.emit = records.append
    logger = logging.getLogger("app.bot.webhook")
    logger.addHandler(handler)
    monkeypatch.setattr(logger, "disabled", False)
    try:
        response = client.post("/telegram/webhook", json=UPDATE, headers=HEADERS)
    finally:
        logger.removeHandler(handler)
    assert response.status_code == 200
    assert [r.getMessage() for r in records] == ["webhook update failed: RuntimeError"]


def test_the_runtime_feeds_the_update_through_the_handlers(sessions, monkeypatch):
    recorder = RecordingSession()
    monkeypatch.setattr(webhook, "make_bot", lambda token: Bot(FAKE_TOKEN, session=recorder))
    ctx = BotContext(ORIGIN, FakeChecker(True), sessions)
    runtime = webhook.WebhookRuntime(FAKE_TOKEN, build_dispatcher(ctx))

    client, _ = build()
    client.app.state.bot_updates = runtime
    response = client.post("/telegram/webhook", json=UPDATE, headers=HEADERS)

    assert response.status_code == 200
    [reply] = recorder.requests
    assert reply.chat_id == 4242 and reply.text.startswith("Ciao Mario!")
    assert reply.reply_markup.inline_keyboard[0][0].web_app.url == f"{ORIGIN}/wc/"


def test_a_body_that_is_not_an_update_is_a_400(sessions, monkeypatch):
    monkeypatch.setattr(webhook, "make_bot", lambda t: Bot(FAKE_TOKEN, session=RecordingSession()))
    runtime = webhook.WebhookRuntime(
        FAKE_TOKEN, build_dispatcher(BotContext(ORIGIN, FakeChecker(True), sessions))
    )
    client, _ = build()
    client.app.state.bot_updates = runtime
    assert client.post("/telegram/webhook", content=b"{}", headers=HEADERS).status_code == 400
    assert client.post("/telegram/webhook", content=b"not json", headers=HEADERS).status_code == 400


def test_the_runtime_is_built_lazily_from_the_app_settings(monkeypatch):
    client, _ = build()
    del client.app.state.bot_updates
    built = []

    class Fake:
        async def feed(self, body: bytes) -> None:
            built.append(body)

    monkeypatch.setattr(
        webhook.WebhookRuntime, "from_app_state", classmethod(lambda cls, r: Fake())
    )
    assert client.post("/telegram/webhook", json=UPDATE, headers=HEADERS).status_code == 200
    assert client.post("/telegram/webhook", json=UPDATE, headers=HEADERS).status_code == 200
    assert len(built) == 2 and client.app.state.bot_updates is not None


def test_a_secret_of_the_wrong_shape_is_refused_at_startup_without_echoing_it():
    from pydantic import ValidationError

    with pytest.raises(ValidationError) as exc:
        make_settings(TELEGRAM_WEBHOOK_SECRET="too short!")
    assert "too short!" not in str(exc.value)
