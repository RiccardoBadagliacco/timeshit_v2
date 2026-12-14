import hashlib
import threading
import time
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.auth.magic import consume_magic_token, issue_magic_token
from app.models import AppUser, LoginToken, WebSession
from tests.auth.helpers import ORIGIN, SESSION_COOKIE


@pytest.fixture
def member(auth_session) -> AppUser:
    user = AppUser(telegram_id=4242, username="mario", first_name="Mario", is_member=True)
    auth_session.add(user)
    auth_session.commit()
    return user


def _magic(web, token: str):
    return web.post("/auth/magic", json={"token": token}, headers={"Origin": ORIGIN})


def test_token_stored_hashed_with_5_min_ttl(auth_session, member):
    token = issue_magic_token(auth_session, member)
    row = auth_session.scalars(select(LoginToken)).one()
    assert len(token) >= 43
    assert row.token_hash == hashlib.sha256(token.encode()).digest()
    assert row.purpose == "magic"
    assert row.expires_at - row.created_at == timedelta(minutes=5)
    assert row.used_at is None


def test_magic_login_is_single_use(web, auth_session, member):
    token = issue_magic_token(auth_session, member)
    auth_session.commit()
    response = _magic(web, token)
    assert response.status_code == 200
    assert response.json()["id"] == member.id
    assert web.cookies.get(SESSION_COOKIE)
    assert web.get("/me/whoami").status_code == 200

    web.cookies.clear()
    assert _magic(web, token).status_code == 401
    assert auth_session.scalar(select(func.count()).select_from(WebSession)) == 1


def test_expired_token_rejected(web, auth_session, member):
    token = issue_magic_token(auth_session, member)
    auth_session.execute(
        update(LoginToken).values(
            created_at=func.now() - timedelta(minutes=10),
            expires_at=func.now() - timedelta(minutes=5),
        )
    )
    auth_session.commit()
    assert _magic(web, token).status_code == 401


def test_new_token_invalidates_previous(web, auth_session, member):
    first = issue_magic_token(auth_session, member)
    second = issue_magic_token(auth_session, member)
    auth_session.commit()
    assert _magic(web, first).status_code == 401
    assert _magic(web, second).status_code == 200


@pytest.mark.parametrize("token", ["", "x" * 200, "unknown-token"])
def test_bogus_tokens_rejected(web, token):
    assert _magic(web, token).status_code in (401, 422)


def test_extra_body_fields_rejected(web, auth_session, member):
    token = issue_magic_token(auth_session, member)
    auth_session.commit()
    response = web.post(
        "/auth/magic", json={"token": token, "user_id": 1}, headers={"Origin": ORIGIN}
    )
    assert response.status_code == 422


def test_magic_rechecks_membership(web, auth_session, member, checker):
    token = issue_magic_token(auth_session, member)
    auth_session.commit()
    checker.result = False
    assert _magic(web, token).status_code == 403
    auth_session.refresh(member)
    assert member.is_member is False
    assert auth_session.scalar(select(func.count()).select_from(WebSession)) == 0
    checker.result = True
    assert _magic(web, token).status_code == 401


def test_magic_requires_origin(web, auth_session, member):
    token = issue_magic_token(auth_session, member)
    auth_session.commit()
    assert web.post("/auth/magic", json={"token": token}).status_code == 403
    assert _magic(web, token).status_code == 200


def test_concurrent_consumption_only_one_wins(auth_engine):
    telegram_id = int(uuid.uuid4().int % 10**12) + 10**12
    with Session(auth_engine) as setup:
        user = AppUser(telegram_id=telegram_id, is_member=True)
        setup.add(user)
        setup.flush()
        user_id = user.id
        token = issue_magic_token(setup, user)
        setup.commit()

    results: list[int | None] = []
    try:
        with Session(auth_engine) as first, Session(auth_engine) as second:
            results.append(consume_magic_token(first, token))

            def contender() -> None:
                results.append(consume_magic_token(second, token))
                second.commit()

            thread = threading.Thread(target=contender)
            thread.start()
            time.sleep(0.3)
            assert thread.is_alive(), "second consumer should block on the row lock"
            first.commit()
            thread.join(timeout=10)
            assert not thread.is_alive()
        assert results == [user_id, None]
    finally:
        with Session(auth_engine) as cleanup:
            cleanup.execute(delete(LoginToken).where(LoginToken.user_id == user_id))
            cleanup.execute(delete(AppUser).where(AppUser.id == user_id))
            cleanup.commit()
