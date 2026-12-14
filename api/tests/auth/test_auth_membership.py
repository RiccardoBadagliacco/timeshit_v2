import json
import logging

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.auth.membership import TelegramMembershipChecker
from app.db import get_session
from app.main import create_app
from app.models import AppUser, WebSession
from tests.auth.helpers import (
    FAKE_TOKEN,
    GROUP_ID,
    ORIGIN,
    make_init_data,
    make_settings,
    make_widget_data,
    tma,
)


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


def _bad_request(description: str | None) -> httpx.Response:
    body = {"ok": False, "error_code": 400}
    if description is not None:
        body["description"] = description
    return httpx.Response(400, json=body)


@pytest.mark.parametrize(
    "description",
    [
        "Bad Request: PARTICIPANT_ID_INVALID",
        "Bad Request: user not found",
        "Bad Request: USER_ID_INVALID",
        "Bad Request: member not found",
        "bad request: Member Not Found",
    ],
)
def test_user_never_joined_is_not_member(description):
    response = _bad_request(description)
    assert _checker(lambda r: response).is_member(1) is False


@pytest.mark.parametrize(
    "description",
    [
        "Bad Request: chat not found",
        "Bad Request: CHAT_ID_INVALID",
        "Bad Request: supergroup chat was deleted",
        "Bad Request",
        None,
    ],
)
def test_other_bad_requests_are_unknown_not_non_member(description):
    response = _bad_request(description)
    assert _checker(lambda r: response).is_member(1) is None


def test_bad_request_with_unreadable_body_is_unknown():
    assert _checker(lambda r: httpx.Response(400, content=b"<html>")).is_member(1) is None
    assert _checker(lambda r: httpx.Response(400, json=["Bad Request"])).is_member(1) is None


def test_unknown_bad_request_is_not_cached():
    calls = []

    def handler(request):
        calls.append(1)
        return _bad_request("Bad Request: chat not found")

    checker = _checker(handler)
    assert checker.is_member(1) is None
    assert checker.is_member(1) is None
    assert len(calls) == 2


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


def test_chat_not_found_warns_without_token(loud_logs):
    checker = _checker(lambda r: _bad_request("Bad Request: chat not found"))
    assert checker.is_member(1) is None
    warnings = [r for r in loud_logs.records if r.levelno == logging.WARNING]
    assert any("chat not found" in r.getMessage() for r in warnings)
    assert FAKE_TOKEN not in loud_logs.text


def test_description_echoing_the_token_is_redacted(loud_logs):
    checker = _checker(lambda r: _bad_request(f"Bad Request: weird bot{FAKE_TOKEN} thing"))
    assert checker.is_member(1) is None
    assert FAKE_TOKEN not in loud_logs.text


def test_cache_purges_expired_entries_on_insert():
    clock = Clock()
    checker = _checker(lambda r: _member_response("member"), clock)
    for telegram_id in range(1, 6):
        checker.is_member(telegram_id)
    assert len(checker._cache) == 5
    clock.now += 601
    checker.is_member(99)
    assert set(checker._cache) == {99}


def test_cache_is_capped():
    checker = TelegramMembershipChecker(
        FAKE_TOKEN,
        GROUP_ID,
        client=httpx.Client(transport=httpx.MockTransport(lambda r: _member_response("member"))),
        clock=Clock(),
        max_keys=3,
    )
    for telegram_id in range(1, 11):
        checker.is_member(telegram_id)
    assert len(checker._cache) == 3
    assert set(checker._cache) == {8, 9, 10}


class _Telegram:
    """Scriptable Bot API: `answer` is what getChatMember replies with next."""

    def __init__(self) -> None:
        self.answer = _member_response("member")

    def __call__(self, request: httpx.Request) -> httpx.Response:
        return self.answer


@pytest.fixture
def telegram() -> _Telegram:
    return _Telegram()


@pytest.fixture
def real_checker_web(auth_session, telegram) -> TestClient:
    checker = TelegramMembershipChecker(
        FAKE_TOKEN,
        GROUP_ID,
        client=httpx.Client(transport=httpx.MockTransport(telegram)),
        ttl_s=0,
        negative_ttl_s=0,
    )
    app = create_app(make_settings(), membership_checker=checker)
    app.dependency_overrides[get_session] = lambda: auth_session
    return TestClient(app, base_url="https://testserver")


def _login(web) -> None:
    response = web.post(
        "/auth/telegram-widget", json=make_widget_data(), headers={"Origin": ORIGIN}
    )
    assert response.status_code == 200


def _active_sessions(auth_session) -> int:
    return auth_session.scalar(
        select(func.count()).select_from(WebSession).where(WebSession.revoked_at.is_(None))
    )


def _member_flag(auth_session) -> bool:
    user = auth_session.scalars(select(AppUser).where(AppUser.telegram_id == 4242)).one()
    auth_session.refresh(user)
    return user.is_member


def test_chat_not_found_keeps_sessions_and_membership(real_checker_web, telegram, auth_session):
    _login(real_checker_web)
    telegram.answer = _bad_request("Bad Request: chat not found")

    assert real_checker_web.get("/me/whoami").status_code == 200
    assert _member_flag(auth_session) is True
    assert _active_sessions(auth_session) == 1


def test_unknown_participant_demotes_and_revokes(real_checker_web, telegram, auth_session):
    _login(real_checker_web)
    telegram.answer = _bad_request("Bad Request: PARTICIPANT_ID_INVALID")

    assert real_checker_web.get("/me/whoami").status_code == 403
    assert _member_flag(auth_session) is False
    assert _active_sessions(auth_session) == 0


def test_chat_not_found_is_fail_closed_for_never_verified_users(
    real_checker_web, telegram, auth_session
):
    telegram.answer = _bad_request("Bad Request: chat not found")

    response = real_checker_web.get("/me/whoami", headers=tma(make_init_data()))

    assert response.status_code == 403
    assert auth_session.scalar(select(func.count()).select_from(AppUser)) == 0
