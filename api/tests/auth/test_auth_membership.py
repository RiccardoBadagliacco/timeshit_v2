import json
import logging

import httpx
import pytest

from app.auth.membership import TelegramMembershipChecker
from tests.auth.helpers import FAKE_TOKEN, GROUP_ID


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def _member_response(status: str, **extra: object) -> httpx.Response:
    return httpx.Response(200, json={"ok": True, "result": {"status": status, **extra}})


def _checker(handler, clock: Clock | None = None) -> TelegramMembershipChecker:
    return TelegramMembershipChecker(
        FAKE_TOKEN,
        GROUP_ID,
        client=httpx.Client(transport=httpx.MockTransport(handler)),
        clock=clock or Clock(),
    )


@pytest.mark.parametrize(
    ("status", "extra", "expected"),
    [
        ("member", {}, True),
        ("administrator", {}, True),
        ("creator", {}, True),
        ("restricted", {"is_member": True}, True),
        ("restricted", {"is_member": False}, False),
        ("left", {}, False),
        ("kicked", {}, False),
    ],
)
def test_status_mapping(status, extra, expected):
    assert _checker(lambda r: _member_response(status, **extra)).is_member(1) is expected


def test_request_targets_configured_group():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _member_response("member")

    _checker(handler).is_member(4242)
    assert seen[0].url.path.endswith("/getChatMember")
    assert json.loads(seen[0].content) == {"chat_id": GROUP_ID, "user_id": 4242}


def test_user_never_joined_is_not_member():
    response = httpx.Response(400, json={"ok": False, "description": "Bad Request"})
    assert _checker(lambda r: response).is_member(1) is False


@pytest.mark.parametrize(
    "handler",
    [
        lambda r: httpx.Response(502),
        lambda r: httpx.Response(429, json={"ok": False}),
        lambda r: httpx.Response(200, content=b"not json"),
        lambda r: _member_response("weird"),
    ],
)
def test_unexpected_answers_are_unknown(handler):
    assert _checker(handler).is_member(1) is None


def test_positive_cache_ttl():
    calls = []
    clock = Clock()

    def handler(request):
        calls.append(1)
        return _member_response("member")

    checker = _checker(handler, clock)
    assert checker.is_member(1) is True
    clock.now += 599
    assert checker.is_member(1) is True
    assert len(calls) == 1
    clock.now += 2
    assert checker.is_member(1) is True
    assert len(calls) == 2


def test_negative_cache_is_shorter():
    calls = []
    clock = Clock()

    def handler(request):
        calls.append(1)
        return _member_response("left")

    checker = _checker(handler, clock)
    assert checker.is_member(1) is False
    clock.now += 59
    checker.is_member(1)
    assert len(calls) == 1
    clock.now += 2
    checker.is_member(1)
    assert len(calls) == 2


def test_unknown_result_not_cached():
    calls = []

    def handler(request):
        calls.append(1)
        raise httpx.ConnectTimeout("timed out", request=request)

    checker = _checker(handler)
    assert checker.is_member(1) is None
    assert checker.is_member(1) is None
    assert len(calls) == 2


@pytest.fixture
def loud_logs(monkeypatch, caplog):
    # alembic's fileConfig in other suites disables pre-existing loggers; re-enable for caplog.
    for name in ("app.auth.membership", "httpx", "httpcore"):
        monkeypatch.setattr(logging.getLogger(name), "disabled", False)
    caplog.set_level(logging.DEBUG)
    return caplog


def test_network_failure_never_leaks_token(loud_logs):

    def handler(request):
        raise httpx.ConnectError(f"cannot reach {request.url}", request=request)

    checker = _checker(handler)
    assert checker.is_member(1) is None
    assert any("unavailable" in r.getMessage() for r in loud_logs.records)
    assert FAKE_TOKEN not in loud_logs.text
    assert FAKE_TOKEN not in repr(checker)


def test_httpx_request_log_is_redacted(loud_logs):
    _checker(lambda r: _member_response("member")).is_member(1)
    assert any("getChatMember" in r.getMessage() for r in loud_logs.records)
    assert FAKE_TOKEN not in loud_logs.text
    assert "bot<redacted>" in loud_logs.text
