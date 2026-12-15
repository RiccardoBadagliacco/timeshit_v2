import datetime as dt
import uuid

from fastapi.testclient import TestClient

from app.db import get_session
from app.main import create_app
from app.models import AppUser
from app.routes.deps_time import get_now
from app.schemas.feed import REACTIONS
from app.services.feed import encode_cursor
from tests.api.social.support import (
    ALICE_TG,
    BOB_TG,
    CAROL_TG,
    MILAN,
    NOW,
    OLD,
    ROME,
    add_reaction,
    feed,
    keys_of,
    raw,
    react,
    seed,
    set_member,
)
from tests.api.test_entries_support import Actor
from tests.auth.helpers import FakeChecker, make_settings

ITEM_KEYS = {
    "id",
    "author",
    "occurred_at",
    "local_date",
    "consistency",
    "size",
    "shape",
    "location",
    "xp",
    "note",
    "tags",
    "reactions",
}
AUTHOR_KEYS = {"handle", "username", "first_name", "photo_url", "is_me"}
ALLOWED_INTEGER_KEYS = {"xp", "count", "season"}


def hour(n: int) -> dt.datetime:
    return NOW - dt.timedelta(hours=n)


def integers_outside(value: object, allowed: set[str]) -> list[tuple[str, int]]:
    found: list[tuple[str, int]] = []

    def walk(node: object, key: str) -> None:
        if isinstance(node, bool):
            return
        if isinstance(node, int) and key not in allowed:
            found.append((key, node))
        elif isinstance(node, dict):
            for k, v in node.items():
                walk(v, k)
        elif isinstance(node, list):
            for v in node:
                walk(v, key)

    walk(value, "")
    return found


def ids(body) -> list[str]:
    return [item["id"] for item in body["items"]]


def test_requires_authentication_and_membership(api_app, db):
    anonymous = TestClient(api_app)
    for query in ("", "?season=2026", "?limit=5"):
        response = anonymous.get(f"/feed{query}")
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "tma"
    app = create_app(make_settings(), membership_checker=FakeChecker(False))
    app.dependency_overrides[get_session] = lambda: db
    app.dependency_overrides[get_now] = lambda: NOW
    outsider = Actor(TestClient(app), ALICE_TG)
    assert outsider.get("/feed").status_code == 403


def test_parameters_are_validated(alice, bob, db):
    entry = seed(db, bob)
    for query in ("?limit=0", "?limit=51", "?limit=-1", "?limit=abc", "?season=1999", "?season=x"):
        assert alice.get(f"/feed{query}").status_code == 422, query
    for cursor in ("", "x", "not base64!", "A" * 200, "A" * 21, str(entry.public_id)):
        assert alice.get(f"/feed?cursor={cursor}").status_code == 422, cursor
    assert alice.get("/feed?season=2031").status_code == 404
    assert len(feed(alice, "?limit=50")["items"]) == 1


def test_an_empty_season_is_an_empty_feed(alice):
    body = feed(alice)
    assert body == {"season": 2027, "items": [], "next_cursor": None}
    assert feed(alice, "?season=2026")["items"] == []


def test_items_are_newest_first_with_exactly_the_public_fields(alice, bob, db):
    older = seed(db, bob, at=hour(5), location="pubblico", note="bel colpo", tags=("caffe", "fast"))
    newer = seed(db, alice, at=hour(1), location="casa", xp=40)
    body = feed(alice)
    assert body["season"] == 2027
    assert body["next_cursor"] is None
    assert ids(body) == [str(newer.public_id), str(older.public_id)]
    mine, theirs = body["items"]
    assert set(mine) == set(theirs) == ITEM_KEYS
    assert set(mine["author"]) == set(theirs["author"]) == AUTHOR_KEYS
    assert mine["author"]["is_me"] is True and theirs["author"]["is_me"] is False
    assert theirs["author"]["handle"] == str(db.get(AppUser, older.user_id).handle)
    assert {k: v for k, v in theirs["author"].items() if k != "handle"} == {
        "username": "bob",
        "first_name": "Bob",
        "photo_url": "https://t.me/i/userpic/320/bob.jpg",
        "is_me": False,
    }
    assert (mine["xp"], mine["location"], mine["note"], mine["tags"]) == (40, "casa", None, [])
    assert (theirs["note"], theirs["tags"], theirs["location"]) == (
        "bel colpo",
        ["caffe", "fast"],
        "pubblico",
    )
    assert (theirs["consistency"], theirs["size"], theirs["shape"]) == (
        "normale",
        "media",
        "serpente",
    )
    assert theirs["local_date"] == "2027-03-10"
    assert dt.datetime.fromisoformat(theirs["occurred_at"]) == hour(5)
    assert [r["emoji"] for r in theirs["reactions"]] == list(REACTIONS)
    assert all(r["count"] == 0 and r["mine"] is False for r in theirs["reactions"])
    for item in body["items"]:
        assert uuid.UUID(item["id"]).version == 4


def test_the_feed_never_carries_coordinates_private_notes_or_internal_ids(alice, bob, carol, db):
    shapes = [
        seed(
            db,
            bob,
            at=hour(1),
            point=MILAN,
            accuracy=4217,
            note="segreto-di-bob-xyz",
            note_private=True,
        ),
        seed(db, carol, at=hour(2), point=ROME, accuracy=4218, note="pubblica", note_private=False),
        seed(
            db,
            alice,
            at=hour(3),
            point=(40.85213, 14.26811),
            accuracy=4219,
            note="segreto-di-alice-xyz",
            note_private=True,
        ),
    ]
    body = feed(alice)
    serialized = raw(body)
    assert len(body["items"]) == 3
    for needle in ("segreto-di-bob-xyz", "segreto-di-alice-xyz", "4217", "4218", "4219"):
        assert needle not in serialized
    for lat, lng in (MILAN, ROME, (40.85213, 14.26811)):
        for value in (lat, lng):
            for text in (repr(value), f"{value:.5f}", f"{value:.4f}", f"{value:.3f}"):
                assert text not in serialized, text
    for telegram_id in (ALICE_TG, BOB_TG, CAROL_TG):
        assert str(telegram_id) not in serialized
    assert keys_of(body["items"]).isdisjoint(
        {
            "lat",
            "lng",
            "latitude",
            "longitude",
            "accuracy",
            "note_private",
            "user_id",
            "entry_id",
            "telegram_id",
            "weight_g",
            "duration_s",
            "deleted_at",
            "legacy_id",
        }
    )
    assert integers_outside(body, ALLOWED_INTEGER_KEYS) == []
    for item in body["items"]:
        assert isinstance(item["id"], str) and uuid.UUID(item["id"])
    notes = {i["id"]: i["note"] for i in body["items"]}
    assert notes == {
        str(shapes[0].public_id): None,
        str(shapes[1].public_id): "pubblica",
        str(shapes[2].public_id): None,
    }


def test_deleted_entries_are_not_in_the_feed(alice, bob, db):
    seed(db, bob, at=hour(1), deleted=True)
    kept = seed(db, bob, at=hour(2))
    assert ids(feed(alice)) == [str(kept.public_id)]


def test_the_feed_is_per_season(alice, bob, db):
    current = seed(db, bob, at=hour(1))
    old = seed(db, bob, at=OLD, year=2026)
    assert ids(feed(alice)) == [str(current.public_id)]
    assert ids(feed(alice, "?season=2027")) == [str(current.public_id)]
    assert ids(feed(alice, "?season=2026")) == [str(old.public_id)]
    assert feed(alice, "?season=2026")["season"] == 2026


def test_former_members_leave_the_running_season_but_stay_in_archived_ones(alice, bob, carol, db):
    kept = seed(db, bob, at=hour(1))
    seed(db, carol, at=hour(2))
    gone_old = seed(db, carol, at=OLD, year=2026)
    set_member(db, carol.user_id, False)
    assert ids(feed(alice)) == [str(kept.public_id)]
    assert ids(feed(alice, "?season=2026")) == [str(gone_old.public_id)]


def test_pagination_walks_every_item_once_newest_first(alice, bob, db):
    entries = [seed(db, bob if i % 2 else alice, at=hour(i + 1)) for i in range(7)]
    expected = [str(e.public_id) for e in entries]
    first = feed(alice, "?limit=3")
    assert ids(first) == expected[:3] and first["next_cursor"]
    second = feed(alice, f"?limit=3&cursor={first['next_cursor']}")
    assert ids(second) == expected[3:6] and second["next_cursor"]
    last = feed(alice, f"?limit=3&cursor={second['next_cursor']}")
    assert ids(last) == expected[6:] and last["next_cursor"] is None
    exact = feed(alice, "?limit=7")
    assert ids(exact) == expected and exact["next_cursor"] is None
    assert feed(alice, "?limit=6")["next_cursor"] is not None


def test_pagination_is_stable_when_every_entry_shares_the_timestamp(alice, bob, carol, db):
    entries = [seed(db, (alice, bob, carol)[i % 3], at=hour(2)) for i in range(11)]
    by_id = sorted(entries, key=lambda e: e.id, reverse=True)
    expected = [str(e.public_id) for e in by_id]
    seen: list[str] = []
    cursor = None
    for _ in range(20):
        body = feed(alice, f"?limit=4{'&cursor=' + cursor if cursor else ''}")
        seen += ids(body)
        cursor = body["next_cursor"]
        if cursor is None:
            break
    assert seen == expected
    assert len(set(seen)) == 11


def test_pagination_survives_new_and_deleted_entries_between_pages(alice, bob, db):
    entries = [seed(db, bob, at=hour(i + 2)) for i in range(6)]
    first = feed(alice, "?limit=3")
    assert ids(first) == [str(e.public_id) for e in entries[:3]]
    seed(db, bob, at=hour(1))
    seed(db, bob, at=NOW)
    entries[2].deleted_at, entries[2].deleted_by = NOW, "user"
    entries[3].deleted_at, entries[3].deleted_by = NOW, "user"
    db.flush()
    second = feed(alice, f"?limit=3&cursor={first['next_cursor']}")
    assert ids(second) == [str(e.public_id) for e in entries[4:]]
    assert second["next_cursor"] is None


def test_a_cursor_is_opaque_and_leaks_neither_ids_nor_times(alice, bob, db):
    entries = [seed(db, bob, at=hour(i + 1)) for i in range(3)]
    cursor = feed(alice, "?limit=1")["next_cursor"]
    assert len(cursor) <= 32
    for entry in entries:
        assert str(entry.id) != cursor
    assert "2027" not in cursor and str(entries[0].occurred_at.year) not in cursor
    assert str(entries[0].public_id) not in cursor


def test_a_cursor_that_points_nowhere_is_an_empty_page(alice, bob, db):
    seed(db, bob)
    body = feed(alice, f"?cursor={encode_cursor(uuid.uuid4())}")
    assert body["items"] == [] and body["next_cursor"] is None


def test_a_cursor_from_another_season_is_an_empty_page(alice, bob, db):
    current = seed(db, bob, at=hour(1))
    old = seed(db, bob, at=OLD, year=2026)
    assert feed(alice, f"?season=2027&cursor={encode_cursor(old.public_id)}")["items"] == []
    assert feed(alice, f"?season=2026&cursor={encode_cursor(current.public_id)}")["items"] == []


def test_reactions_are_summarised_per_viewer(alice, bob, carol, db):
    entry = seed(db, bob, at=hour(1))
    other = seed(db, bob, at=hour(2))
    assert react(alice, entry.public_id, "flush").status_code == 200
    assert react(carol, entry.public_id, "flush").status_code == 200
    assert react(alice, entry.public_id, "naso").status_code == 200
    assert react(bob, other.public_id, "rispetto").status_code == 200

    def summary(viewer: Actor, index: int) -> dict[str, tuple[int, bool]]:
        item = feed(viewer)["items"][index]
        return {r["emoji"]: (r["count"], r["mine"]) for r in item["reactions"]}

    assert summary(alice, 0) == {"flush": (2, True), "rispetto": (0, False), "naso": (1, True)}
    assert summary(bob, 0) == {"flush": (2, False), "rispetto": (0, False), "naso": (1, False)}
    assert summary(carol, 0) == {"flush": (2, True), "rispetto": (0, False), "naso": (1, False)}
    assert summary(bob, 1) == {"flush": (0, False), "rispetto": (1, True), "naso": (0, False)}
    assert summary(alice, 1) == {"flush": (0, False), "rispetto": (1, False), "naso": (0, False)}
    for body in (feed(alice), feed(bob)):
        assert set(keys_of(body["items"][0]["reactions"])) == {"emoji", "count", "mine"}


def test_reactions_of_former_members_follow_the_population_rule(alice, bob, carol, db):
    current = seed(db, bob, at=hour(1))
    old = seed(db, bob, at=OLD, year=2026)
    for entry in (current, old):
        add_reaction(db, entry, carol, "flush")
        add_reaction(db, entry, alice, "naso")
    set_member(db, carol.user_id, False)

    def counts(query: str) -> dict[str, int]:
        return {r["emoji"]: r["count"] for r in feed(alice, query)["items"][0]["reactions"]}

    assert counts("") == {"flush": 0, "rispetto": 0, "naso": 1}
    assert counts("?season=2026") == {"flush": 1, "rispetto": 0, "naso": 1}
