import datetime as dt
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.db import get_session
from app.gamification.config import available_seasons, load_season_config
from app.main import create_app
from app.models import PoopEntry
from app.routes.deps_time import get_now
from app.services import geo as geo_svc
from app.services.geo import PRIVATE_LOCATIONS
from tests.api.social.support import (
    ALICE_TG,
    MILAN,
    NOW,
    ROME,
    TURIN,
    integers_outside,
    keys_of,
    raw,
    seed,
    set_member,
)
from tests.api.test_entries_support import Actor
from tests.auth.helpers import FakeChecker, make_settings

POINT_KEYS = {
    "id",
    "author",
    "lat",
    "lng",
    "occurred_at",
    "local_date",
    "consistency",
    "size",
    "location",
    "xp",
    "note",
    "tags",
}
AUTHOR_KEYS = {"handle", "username", "first_name", "photo_url", "is_me"}
FORBIDDEN_KEYS = {
    "accuracy",
    "telegram_id",
    "user_id",
    "entry_id",
    "note_private",
    "deleted_at",
    "created_at",
    "weight_g",
}
ARCHIVED = dt.datetime(2026, 5, 5, 12, 0, tzinfo=dt.UTC)


def geo(actor: Actor, query: str = ""):
    response = actor.get(f"/geo{query}")
    assert response.status_code == 200, response.text
    return response.json()


def by_id(body) -> dict[str, dict]:
    return {p["id"]: p for p in body["points"]}


def test_requires_authentication_and_membership(api_app, db):
    anonymous = TestClient(api_app)
    for query in ("", "?scope=all", "?season=2026&scope=all"):
        response = anonymous.get(f"/geo{query}")
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "tma"
    app = create_app(make_settings(), membership_checker=FakeChecker(False))
    app.dependency_overrides[get_session] = lambda: db
    app.dependency_overrides[get_now] = lambda: NOW
    outsider = Actor(TestClient(app), ALICE_TG)
    assert outsider.get("/geo").status_code == 403
    assert outsider.get("/geo?scope=all").status_code == 403


def test_scope_and_season_are_validated(alice):
    for query in ("?scope=everyone", "?scope=", "?season=1999", "?season=abc"):
        assert alice.get(f"/geo{query}").status_code == 422
    assert alice.get("/geo?season=2031").status_code == 404


def test_mine_is_the_callers_exact_points_newest_first(alice, bob, db):
    older = seed(db, alice, at=NOW - dt.timedelta(days=2), point=MILAN, location="lavoro")
    newer = seed(
        db,
        alice,
        at=NOW - dt.timedelta(hours=1),
        point=ROME,
        location="casa",
        note="solo mia",
        note_private=True,
        tags=("lungo", "caffe"),
        xp=40,
    )
    seed(db, alice, at=NOW, point=None)
    seed(db, alice, at=NOW, point=TURIN, deleted=True)
    seed(db, alice, at=NOW, point=TURIN, year=2026)
    seed(db, bob, at=NOW, point=TURIN)

    response = alice.get("/geo")
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert set(body) == {"season", "scope", "points"}
    assert (body["season"], body["scope"]) == (2027, "mine")
    assert [p["id"] for p in body["points"]] == [str(newer.public_id), str(older.public_id)]
    assert body["points"][0] == {
        "id": str(newer.public_id),
        "author": {
            "handle": body["points"][0]["author"]["handle"],
            "username": "alice",
            "first_name": "Alice",
            "photo_url": "https://t.me/i/userpic/320/alice.jpg",
            "is_me": True,
        },
        "lat": ROME[0],
        "lng": ROME[1],
        "occurred_at": "2027-03-10T09:00:00Z",
        "local_date": "2027-03-10",
        "consistency": "normale",
        "size": "media",
        "location": "casa",
        "xp": 40,
        "note": "solo mia",
        "tags": ["lungo", "caffe"],
    }
    assert str(TURIN[0]) not in raw(body)


def test_mine_follows_the_season_parameter(alice, db):
    seed(db, alice, point=MILAN)
    seed(db, alice, point=ROME, year=2026, at=ARCHIVED)
    assert [p["lat"] for p in geo(alice, "?season=2026")["points"]] == [ROME[0]]
    assert [p["lat"] for p in geo(alice, "?season=2027")["points"]] == [MILAN[0]]
    assert geo(alice, "?season=2026")["season"] == 2026


def test_all_shows_every_members_session_at_its_exact_position(alice, bob, carol, db):
    mine = seed(db, alice, at=NOW - dt.timedelta(hours=3), point=ROME, tags=("mia",))
    first = seed(db, bob, at=NOW - dt.timedelta(hours=1), point=MILAN, note="pubblica", xp=33)
    second = seed(db, carol, at=NOW - dt.timedelta(hours=2), point=(MILAN[0] + 1e-5, MILAN[1]))
    third = seed(db, bob, at=NOW - dt.timedelta(hours=4), point=TURIN, tags=("a", "b"))

    body = geo(alice, "?scope=all")
    assert body["scope"] == "all"
    assert [p["id"] for p in body["points"]] == [
        str(e.public_id) for e in (first, second, mine, third)
    ]
    points = by_id(body)
    assert (points[str(first.public_id)]["lat"], points[str(first.public_id)]["lng"]) == MILAN
    assert points[str(second.public_id)]["lat"] == MILAN[0] + 1e-5
    assert points[str(first.public_id)]["note"] == "pubblica"
    assert points[str(first.public_id)]["xp"] == 33
    assert points[str(third.public_id)]["tags"] == ["a", "b"]
    assert points[str(first.public_id)]["author"]["username"] == "bob"
    assert points[str(first.public_id)]["author"]["is_me"] is False
    assert points[str(mine.public_id)]["author"]["is_me"] is True
    assert points[str(mine.public_id)]["tags"] == ["mia"]


def test_the_author_handle_is_opaque_and_stable(alice, bob, db):
    seed(db, bob, point=MILAN)
    seed(db, bob, point=ROME)
    handles = {p["author"]["handle"] for p in geo(alice, "?scope=all")["points"]}
    assert len(handles) == 1
    handle = handles.pop()
    assert str(uuid.UUID(handle)) == handle
    assert str(bob.telegram_id) not in handle
    assert handle not in (str(bob.user_id), str(alice.user_id))


@pytest.mark.parametrize("home", PRIVATE_LOCATIONS)
def test_other_players_homes_are_absent_from_the_group_map(alice, bob, carol, db, home):
    seed(db, bob, point=MILAN, location=home)
    seed(db, carol, point=MILAN, location=home)
    seed(db, bob, point=ROME, location=home, year=2026, at=ARCHIVED)
    kept = seed(db, bob, point=TURIN, location="lavoro")
    body = geo(alice, "?scope=all")
    assert [p["id"] for p in body["points"]] == [str(kept.public_id)]
    assert geo(alice, "?scope=all&season=2026")["points"] == []


def test_own_homes_stay_visible_to_their_owner_in_both_scopes(alice, bob, db):
    seed(db, alice, point=MILAN, location="casa")
    seed(db, alice, point=ROME, location="ospite")
    seed(db, bob, point=TURIN, location="casa")
    for query in ("", "?scope=all"):
        body = geo(alice, query)
        assert sorted(p["location"] for p in body["points"]) == ["casa", "ospite"]
        assert all(p["author"]["is_me"] for p in body["points"])


def test_other_players_private_notes_are_null_and_the_callers_own_are_shown(alice, bob, db):
    secret = seed(db, bob, point=MILAN, note="segreto di bob", note_private=True)
    public = seed(db, bob, point=ROME, note="nota di bob")
    mine_private = seed(db, alice, point=TURIN, note="segreto di alice", note_private=True)
    mine_public = seed(db, alice, point=TURIN, note="nota di alice")
    nothing = seed(db, bob, point=MILAN, note=None)

    body = geo(alice, "?scope=all")
    points = by_id(body)
    assert points[str(secret.public_id)]["note"] is None
    assert points[str(public.public_id)]["note"] == "nota di bob"
    assert points[str(nothing.public_id)]["note"] is None
    assert points[str(mine_private.public_id)]["note"] == "segreto di alice"
    assert points[str(mine_public.public_id)]["note"] == "nota di alice"
    assert "segreto di bob" not in raw(body)

    from_bob = by_id(geo(bob, "?scope=all"))
    assert from_bob[str(secret.public_id)]["note"] == "segreto di bob"
    assert from_bob[str(mine_private.public_id)]["note"] is None
    assert "segreto di alice" not in raw(from_bob)


def test_the_response_carries_no_accuracy_no_telegram_id_and_no_numeric_id(alice, bob, carol, db):
    seed(db, bob, point=MILAN, accuracy=98765, note="x", note_private=True)
    seed(db, carol, point=ROME, accuracy=98766, tags=("t",))
    seed(db, alice, point=TURIN, accuracy=98767)
    for query in ("", "?scope=all"):
        body = geo(alice, query)
        text = raw(body)
        assert body["points"]
        assert keys_of(body["points"]) == POINT_KEYS | AUTHOR_KEYS
        assert FORBIDDEN_KEYS.isdisjoint(keys_of(body))
        assert integers_outside(body, {"xp", "season"}) == []
        for person in (alice, bob, carol):
            assert str(person.telegram_id) not in text


def test_io_scope_returns_only_the_callers_points(alice, bob, carol, db):
    mine = seed(db, alice, point=MILAN)
    seed(db, bob, point=ROME)
    seed(db, carol, point=TURIN)
    for query in ("", "?scope=mine"):
        body = geo(alice, query)
        assert body["scope"] == "mine"
        assert [p["id"] for p in body["points"]] == [str(mine.public_id)]
    assert len(geo(alice, "?scope=all")["points"]) == 3


def test_deleted_and_coordinate_less_entries_are_absent(alice, bob, carol, db):
    kept = seed(db, bob, point=TURIN)
    seed(db, carol, point=ROME, deleted=True)
    seed(db, carol, point=None)
    seed(db, alice, point=MILAN, deleted=True)
    assert [p["id"] for p in geo(alice, "?scope=all")["points"]] == [str(kept.public_id)]


def test_points_are_per_season(alice, bob, db):
    old = seed(db, bob, point=ROME, year=2026, at=ARCHIVED)
    current = seed(db, bob, point=MILAN)
    assert [p["id"] for p in geo(alice, "?scope=all")["points"]] == [str(current.public_id)]
    assert [p["id"] for p in geo(alice, "?scope=all&season=2026")["points"]] == [str(old.public_id)]


def test_former_members_leave_the_running_season_but_stay_in_archived_ones(alice, bob, carol, db):
    seed(db, bob, point=ROME)
    carol_now = seed(db, carol, point=MILAN)
    carol_then = seed(db, carol, point=TURIN, year=2026, at=ARCHIVED)
    bob_then = seed(db, bob, point=ROME, year=2026, at=ARCHIVED)
    assert len(geo(alice, "?scope=all")["points"]) == 2

    set_member(db, bob.user_id, False)
    running = geo(alice, "?scope=all")
    assert [p["id"] for p in running["points"]] == [str(carol_now.public_id)]
    archived = geo(alice, "?scope=all&season=2026")
    assert {p["id"] for p in archived["points"]} == {
        str(carol_then.public_id),
        str(bob_then.public_id),
    }


def test_the_cap_keeps_the_newest_points(alice, bob, db, monkeypatch):
    monkeypatch.setattr(geo_svc, "MAX_ROWS", 3)
    entries = [
        seed(db, bob if n % 2 else alice, at=NOW - dt.timedelta(hours=n), point=MILAN)
        for n in range(6)
    ]
    ids = [p["id"] for p in geo(alice, "?scope=all")["points"]]
    assert ids == [str(e.public_id) for e in entries[:3]]


def test_nothing_is_modified_by_reading(alice, bob, carol, db):
    seed(db, bob, point=MILAN)
    seed(db, carol, point=MILAN)
    before = db.scalar(select(func.count()).select_from(PoopEntry))
    geo(alice, "?scope=all")
    assert db.scalar(select(func.count()).select_from(PoopEntry)) == before


@pytest.mark.parametrize("year", available_seasons())
def test_every_home_like_location_of_every_season_is_private(year):
    # The season configs carry no "home" flag, so the guard is by code and by label: a renamed
    # casa/ospite, or a new location that says "casa", breaks this instead of leaking to the map.
    locations = load_season_config(year).location
    assert set(PRIVATE_LOCATIONS) <= set(locations)
    home_like = {code for code, cat in locations.items() if "casa" in cat.label.lower()}
    assert home_like <= set(PRIVATE_LOCATIONS)
