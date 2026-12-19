import logging

import pytest
from fastapi.testclient import TestClient

from app.oscar.tickets import TICKET_TTL_S, TicketStore
from tests.auth.helpers import (
    CSRF_COOKIE,
    ORIGIN,
    make_init_data,
    make_settings,
    make_widget_data,
    tma,
)

ADMIN_TG = 9001


def member(telegram_id: int = 4242, **profile: str) -> dict[str, str]:
    user = {"id": telegram_id, "first_name": "Mario", "username": "mario", **profile}
    return tma(make_init_data(user=user))


@pytest.fixture
def admin_client(build_app) -> TestClient:
    return TestClient(build_app(make_settings(ADMIN_TELEGRAM_IDS=frozenset({ADMIN_TG}))))


def ask(client: TestClient, role: object, headers: dict[str, str]):
    return client.post("/oscar/ticket", json={"role": role}, headers=headers)


def test_unauthenticated_is_401_and_non_members_are_403(client, build_app):
    assert client.post("/oscar/ticket", json={"role": "cam"}).status_code == 401
    outsider = TestClient(build_app(), raise_server_exceptions=False)
    outsider.app.state.membership_checker.result = False
    assert ask(outsider, "cam", member()).status_code == 403


def test_a_member_gets_a_ticket_for_a_cam(client):
    response = ask(client, "cam", member())
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"ticket", "expires_in_s"}
    assert body["expires_in_s"] == TICKET_TTL_S == 30
    assert len(body["ticket"]) >= 43
    assert response.headers["cache-control"] == "no-store"


def test_the_ticket_is_bound_to_who_asked_and_for_what(client, auth_session):
    token = ask(client, "cam", member(4242, first_name="Mario")).json()["ticket"]
    ticket = client.app.state.oscar.tickets.consume(token)
    from sqlalchemy import select

    from app.models import AppUser

    user = auth_session.scalars(select(AppUser).where(AppUser.telegram_id == 4242)).one()
    assert (ticket.user_id, ticket.name, ticket.role) == (user.id, "Mario", "cam")
    assert client.app.state.oscar.tickets.consume(token) is None


def test_the_name_falls_back_to_the_username_and_is_cleaned(client):
    runtime = client.app.state.oscar
    token = ask(client, "cam", member(5, first_name="")).json()["ticket"]
    assert runtime.tickets.consume(token).name == "@mario"
    token = ask(client, "cam", member(6, first_name="Ann\u202eevil\n" + "x" * 200)).json()["ticket"]
    name = runtime.tickets.consume(token).name
    assert "\u202e" not in name and "\n" not in name and len(name) <= 64


def test_an_admin_gets_tickets_for_every_role(admin_client):
    for role in ("cam", "regia", "tv"):
        assert ask(admin_client, role, member(ADMIN_TG)).status_code == 200


@pytest.mark.parametrize("role", ["regia", "tv"])
def test_a_non_admin_asking_for_regia_or_tv_sees_an_unknown_route(admin_client, role):
    unknown = admin_client.post("/no-such-route", json={"role": role}, headers=member(4242))
    response = ask(admin_client, role, member(4242))
    assert unknown.status_code == 404
    assert (response.status_code, response.content) == (404, unknown.content)
    assert dict(response.headers) == dict(unknown.headers)
    assert len(admin_client.app.state.oscar.tickets) == 0


def test_a_non_admin_can_still_get_a_cam(admin_client):
    assert ask(admin_client, "cam", member(4242)).status_code == 200


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"role": "admin"},
        {"role": ""},
        {"role": None},
        {"role": ["cam"]},
        {"role": "cam", "x": 1},
    ],
)
def test_a_bad_body_is_422(client, body):
    assert client.post("/oscar/ticket", json=body, headers=member()).status_code == 422
    assert client.post("/oscar/ticket", content=b"nope", headers=member()).status_code == 422


def test_tickets_share_the_write_rate_limit(client):
    statuses = [ask(client, "cam", member()).status_code for _ in range(31)]
    assert statuses == [200] * 30 + [429]
    assert int(ask(client, "cam", member()).headers["retry-after"]) >= 1


def test_one_user_cannot_flood_the_store(client):
    for _ in range(25):
        assert ask(client, "cam", member()).status_code == 200
    assert len(client.app.state.oscar.tickets) == 5


def test_a_full_store_answers_429_with_retry_after(client):
    client.app.state.oscar.tickets = TicketStore(max_total=0)
    response = ask(client, "cam", member())
    assert response.status_code == 429
    assert response.headers["retry-after"] == "30"


def test_the_cookie_session_needs_csrf_like_every_other_write(web):
    login = web.post("/auth/telegram-widget", json=make_widget_data(), headers={"Origin": ORIGIN})
    assert login.status_code == 200
    assert web.post("/oscar/ticket", json={"role": "cam"}).status_code == 403
    bad = {"Origin": "https://evil.example", "X-CSRF-Token": web.cookies.get(CSRF_COOKIE)}
    assert web.post("/oscar/ticket", json={"role": "cam"}, headers=bad).status_code == 403
    good = {"Origin": ORIGIN, "X-CSRF-Token": web.cookies.get(CSRF_COOKIE)}
    assert web.post("/oscar/ticket", json={"role": "cam"}, headers=good).status_code == 200


def test_the_ticket_never_reaches_the_logs(client, caplog):
    caplog.set_level(logging.DEBUG)
    token = ask(client, "cam", member()).json()["ticket"]
    assert token not in "\n".join(r.getMessage() for r in caplog.records)


def test_the_endpoint_is_in_the_contract_and_the_socket_is_not(client):
    paths = client.app.openapi()["paths"]
    assert "/oscar/ticket" in paths
    assert not any(p.endswith("/ws") for p in paths)
