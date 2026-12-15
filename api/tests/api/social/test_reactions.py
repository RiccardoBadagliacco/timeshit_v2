import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.db import get_session
from app.main import create_app
from app.models import EntryReaction, Outbox
from app.routes.deps_time import get_now
from app.schemas.feed import REACTIONS
from app.security.rate_limit import TokenBucketLimiter
from tests.api.social.support import (
    ALICE_TG,
    NOW,
    OLD,
    feed,
    keys_of,
    raw_without_uuids,
    react,
    seed,
    set_member,
)
from tests.api.test_entries_support import Actor
from tests.auth.helpers import (
    CSRF_COOKIE,
    ORIGIN,
    FakeChecker,
    make_settings,
    make_widget_data,
)


def summary(response) -> dict[str, tuple[int, bool]]:
    assert response.status_code == 200, response.text
    return {r["emoji"]: (r["count"], r["mine"]) for r in response.json()["reactions"]}


def stored(db) -> list[tuple[int, int, str]]:
    rows = db.execute(
        select(EntryReaction.entry_id, EntryReaction.user_id, EntryReaction.emoji).order_by(
            EntryReaction.entry_id, EntryReaction.user_id, EntryReaction.emoji
        )
    )
    return [tuple(r) for r in rows]


NONE = {"flush": (0, False), "rispetto": (0, False), "naso": (0, False)}


def test_requires_authentication_and_membership(api_app, bob, db):
    entry = seed(db, bob)
    anonymous = TestClient(api_app)
    for send in (anonymous.put, anonymous.delete):
        response = send(f"/feed/{entry.public_id}/reactions/flush")
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "tma"
    app = create_app(make_settings(), membership_checker=FakeChecker(False))
    app.dependency_overrides[get_session] = lambda: db
    app.dependency_overrides[get_now] = lambda: NOW
    outsider = Actor(TestClient(app), ALICE_TG)
    assert react(outsider, entry.public_id, "flush").status_code == 403
    assert react(outsider, entry.public_id, "flush", remove=True).status_code == 403
    assert stored(db) == []


def test_adding_is_idempotent_and_returns_the_updated_summary(alice, bob, db):
    entry = seed(db, bob)
    first = react(alice, entry.public_id, "flush")
    assert first.status_code == 200
    assert set(first.json()) == {"id", "reactions"}
    assert first.json()["id"] == str(entry.public_id)
    assert summary(first) == NONE | {"flush": (1, True)}
    assert [r["emoji"] for r in first.json()["reactions"]] == list(REACTIONS)
    for _ in range(3):
        assert summary(react(alice, entry.public_id, "flush")) == NONE | {"flush": (1, True)}
    assert stored(db) == [(entry.id, alice.user_id, "flush")]


def test_removing_is_idempotent_and_removing_nothing_is_fine(alice, bob, db):
    entry = seed(db, bob)
    assert summary(react(alice, entry.public_id, "naso", remove=True)) == NONE
    react(alice, entry.public_id, "naso")
    react(alice, entry.public_id, "rispetto")
    assert summary(react(alice, entry.public_id, "naso", remove=True)) == NONE | {
        "rispetto": (1, True)
    }
    assert summary(react(alice, entry.public_id, "naso", remove=True)) == NONE | {
        "rispetto": (1, True)
    }
    assert stored(db) == [(entry.id, alice.user_id, "rispetto")]


def test_reactions_add_up_across_users_and_emoji_independently(alice, bob, carol, db):
    entry = seed(db, bob)
    react(alice, entry.public_id, "flush")
    react(bob, entry.public_id, "flush")
    react(carol, entry.public_id, "flush")
    react(carol, entry.public_id, "naso")
    after_alice = summary(react(alice, entry.public_id, "flush", remove=True))
    assert after_alice == {"flush": (2, False), "rispetto": (0, False), "naso": (1, False)}
    assert summary(react(carol, entry.public_id, "rispetto")) == {
        "flush": (2, True),
        "rispetto": (1, True),
        "naso": (1, True),
    }
    assert len(stored(db)) == 4


def test_reacting_to_your_own_entry_is_allowed(alice, db):
    entry = seed(db, alice)
    assert summary(react(alice, entry.public_id, "rispetto")) == NONE | {"rispetto": (1, True)}
    assert feed(alice)["items"][0]["reactions"][1] == {
        "emoji": "rispetto",
        "count": 1,
        "mine": True,
    }


@pytest.mark.parametrize(
    "emoji",
    ["%F0%9F%92%A9", "poop", "FLUSH", "flush%20", "flush,naso", "0", "x" * 200, "%00"],
)
def test_only_the_allowlisted_reactions_are_accepted(alice, bob, db, emoji):
    entry = seed(db, bob)
    for send in (alice.client.put, alice.client.delete):
        response = send(f"/feed/{entry.public_id}/reactions/{emoji}", headers=alice.headers)
        assert response.status_code == 422, (emoji, response.status_code)
    assert stored(db) == []


def test_the_allowlist_is_the_mockups_three_reactions():
    assert REACTIONS == ("flush", "rispetto", "naso")


def test_an_unknown_emoji_is_422_even_for_an_unknown_entry(alice):
    response = react(alice, uuid.uuid4(), "poop")
    assert response.status_code == 422


def test_closed_seasons_cannot_be_reacted_to(alice, bob, db):
    old = seed(db, bob, year=2026, at=OLD)
    old_mine = seed(db, alice, year=2026, at=OLD)
    db.add(EntryReaction(entry_id=old.id, user_id=alice.user_id, emoji="flush"))
    db.flush()
    before = stored(db)
    for target in (old, old_mine):
        for remove in (False, True):
            response = react(alice, target.public_id, "naso", remove=remove)
            assert (response.status_code, response.json()) == (409, {"detail": "season_closed"})
    assert react(alice, old.public_id, "flush", remove=True).status_code == 409
    assert stored(db) == before


def test_deleted_and_unknown_entries_are_the_same_generic_404(alice, bob, db):
    deleted = seed(db, bob, deleted=True)
    missing = uuid.uuid4()
    bodies = set()
    for public_id in (deleted.public_id, missing):
        for remove in (False, True):
            response = react(alice, public_id, "flush", remove=remove)
            assert response.status_code == 404
            bodies.add(response.text)
    assert bodies == {'{"detail":"entry_not_found"}'}
    assert stored(db) == []


def test_a_malformed_entry_id_is_rejected_before_touching_the_database(alice):
    for bad in ("1", "not-a-uuid", "0", "%20"):
        response = alice.client.put(f"/feed/{bad}/reactions/flush", headers=alice.headers)
        assert response.status_code == 422, bad


def test_an_entry_deleted_after_reacting_takes_its_reactions_out_of_reach(alice, bob, db):
    entry = seed(db, bob)
    react(alice, entry.public_id, "flush")
    entry.deleted_at, entry.deleted_by = NOW, "user"
    db.flush()
    assert react(alice, entry.public_id, "flush", remove=True).status_code == 404
    assert feed(alice)["items"] == []


def test_entries_of_former_members_cannot_be_reacted_to_in_the_running_season(
    alice, bob, carol, db
):
    hidden = seed(db, carol)
    old = seed(db, carol, year=2026, at=OLD)
    set_member(db, carol.user_id, False)
    response = react(alice, hidden.public_id, "flush")
    assert (response.status_code, response.json()) == (404, {"detail": "entry_not_found"})
    assert react(alice, old.public_id, "flush").status_code == 409
    assert stored(db) == []


def test_the_response_never_carries_internal_identifiers_or_private_data(alice, bob, db):
    entry = seed(db, bob, point=(45.46427, 9.18951), accuracy=4217, note="priv", note_private=True)
    response = react(alice, entry.public_id, "flush")
    body = response.json()
    serialized = raw_without_uuids(body)
    assert keys_of(body) == {"id", "reactions", "emoji", "count", "mine"}
    for needle in ("45.464", "9.189", "4217", "priv", str(ALICE_TG)):
        assert needle not in serialized
    assert uuid.UUID(body["id"]) == entry.public_id


def test_reacting_changes_nothing_but_the_reaction(alice, bob, db):
    entry = seed(db, bob)
    outbox_before = db.scalar(select(func.count()).select_from(Outbox))
    react(alice, entry.public_id, "flush")
    react(alice, entry.public_id, "flush", remove=True)
    db.refresh(entry)
    assert (entry.xp_awarded, entry.deleted_at) == (25, None)
    assert db.scalar(select(func.count()).select_from(Outbox)) == outbox_before


def test_cookie_sessions_need_csrf_on_put_and_delete(api_app, bob, db):
    entry = seed(db, bob)
    path = f"/feed/{entry.public_id}/reactions/flush"
    web = TestClient(api_app, base_url="https://testserver")
    login = web.post("/auth/telegram-widget", json=make_widget_data(), headers={"Origin": ORIGIN})
    assert login.status_code == 200
    assert web.get("/feed").status_code == 200
    token = web.cookies.get(CSRF_COOKIE)
    for send in (web.put, web.delete):
        assert send(path, headers={"Origin": ORIGIN}).status_code == 403
        assert send(path, headers={"Origin": ORIGIN, "X-CSRF-Token": "nope"}).status_code == 403
        assert send(path, headers={"X-CSRF-Token": token}).status_code == 403
        wrong_origin = {"Origin": "https://evil.example", "X-CSRF-Token": token}
        assert send(path, headers=wrong_origin).status_code == 403
    assert stored(db) == []
    ok = {"Origin": ORIGIN, "X-CSRF-Token": token}
    assert web.put(path, headers=ok).status_code == 200
    assert len(stored(db)) == 1
    assert web.delete(path, headers=ok).status_code == 200
    assert stored(db) == []


def test_reactions_are_rate_limited_like_the_other_writes(api_app, alice, bob, db):
    entry = seed(db, bob)
    api_app.state.write_limiter = TokenBucketLimiter(capacity=2, per_seconds=3600)
    assert react(alice, entry.public_id, "flush").status_code == 200
    assert react(alice, entry.public_id, "naso").status_code == 200
    limited = react(alice, entry.public_id, "rispetto")
    assert limited.status_code == 429
    assert int(limited.headers["retry-after"]) >= 1
    assert react(alice, entry.public_id, "flush", remove=True).status_code == 429
    assert feed(alice)["items"][0]["reactions"][0]["count"] == 1
    assert len(stored(db)) == 2
