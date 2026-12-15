import datetime as dt
import math
import random

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.db import get_session
from app.gamification.config import available_seasons, load_season_config
from app.main import create_app
from app.models import PoopEntry
from app.routes.deps_time import get_now
from app.services.geo import (
    CELL_LAT_DEG,
    CELL_SIZE_M,
    PRIVATE_LOCATIONS,
    cell_center,
    lng_step_deg,
)
from tests.api.social.support import (
    ALICE_TG,
    MILAN,
    NOW,
    ROME,
    TURIN,
    keys_of,
    raw,
    seed,
    set_member,
)
from tests.api.test_entries_support import Actor
from tests.auth.helpers import FakeChecker, make_settings

EARTH_RADIUS_M = 6_371_000


def geo(actor: Actor, query: str = ""):
    response = actor.get(f"/geo{query}")
    assert response.status_code == 200, response.text
    return response.json()


def nearby(point: tuple[float, float], dlat: float = 0.0002, dlng: float = 0.0002):
    return point[0] + dlat, point[1] + dlng


def reference_cell(lat: float, lng: float) -> tuple[float, float]:
    """The documented grid, written independently of the service: ~500 m cells, rows by latitude."""
    row = math.floor(lat / CELL_LAT_DEG)
    centre_lat = (row + 0.5) * CELL_LAT_DEG
    step = CELL_LAT_DEG / max(math.cos(math.radians(centre_lat)), 0.01)
    col = math.floor(lng / step)
    return round(centre_lat, 5), round((col + 0.5) * step, 5)


def distance_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    (la1, lo1), (la2, lo2) = (tuple(map(math.radians, p)) for p in (a, b))
    h = (
        math.sin((la2 - la1) / 2) ** 2
        + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(h))


def cells_of(body) -> dict[tuple[float, float], int]:
    return {(c["lat"], c["lng"]): c["count"] for c in body["cells"]}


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
    newer = seed(db, alice, at=NOW - dt.timedelta(hours=1), point=ROME, location="casa")
    seed(db, alice, at=NOW, point=None)
    seed(db, alice, at=NOW, point=TURIN, deleted=True)
    seed(db, alice, at=NOW, point=TURIN, year=2026)
    seed(db, bob, at=NOW, point=TURIN)

    response = alice.get("/geo")
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert set(body) == {"season", "scope", "cell_size_m", "mine", "cells"}
    assert (body["season"], body["scope"], body["cell_size_m"]) == (2027, "mine", CELL_SIZE_M)
    assert body["cells"] == []
    assert [set(p) for p in body["mine"]] == [{"id", "lat", "lng", "location", "local_date"}] * 2
    assert body["mine"][0] == {
        "id": str(newer.public_id),
        "lat": ROME[0],
        "lng": ROME[1],
        "location": "casa",
        "local_date": "2027-03-10",
    }
    assert (body["mine"][1]["id"], body["mine"][1]["lat"]) == (str(older.public_id), MILAN[0])
    assert str(TURIN[0]) not in raw(body)


def test_mine_follows_the_season_parameter(alice, db):
    seed(db, alice, point=MILAN)
    seed(db, alice, point=ROME, year=2026, at=dt.datetime(2026, 6, 1, 8, 0, tzinfo=dt.UTC))
    assert [p["lat"] for p in geo(alice, "?season=2026")["mine"]] == [ROME[0]]
    assert [p["lat"] for p in geo(alice, "?season=2027")["mine"]] == [MILAN[0]]
    assert geo(alice, "?season=2026")["season"] == 2026


def test_all_never_returns_another_players_exact_coordinates(alice, bob, carol, db):
    others = [
        (bob, MILAN),
        (carol, nearby(MILAN)),
        (bob, TURIN),
        (carol, nearby(TURIN, 0.0001, -0.0003)),
        (bob, (41.89121, 12.49123)),
        (carol, (41.89321, 12.49023)),
    ]
    for actor, point in others:
        seed(db, actor, point=point)
    mine = seed(db, alice, point=(40.85213, 14.26811)).public_id

    body = geo(alice, "?scope=all")
    serialized = raw(body)
    assert len(body["cells"]) == 3
    for _, (lat, lng) in others:
        for value in (lat, lng):
            for text in (repr(value), f"{value:.6f}", f"{value:.5f}", f"{value:.4f}"):
                assert text not in serialized, text
    assert body["mine"][0]["id"] == str(mine)
    assert body["mine"][0]["lat"] == 40.85213
    for cell in body["cells"]:
        assert all((cell["lat"], cell["lng"]) != point for _, point in others)
    assert keys_of(body["cells"]) == {"lat", "lng", "count"}


def test_cells_are_centres_of_a_roughly_500_m_grid(alice, bob, carol, db):
    first, second = nearby(MILAN), nearby(MILAN, 0.0003, 0.0004)
    assert reference_cell(*first) == reference_cell(*second) == reference_cell(*MILAN)
    seed(db, bob, point=first)
    seed(db, carol, point=second)
    seed(db, carol, point=MILAN)
    seed(db, bob, point=ROME)
    seed(db, carol, point=ROME)

    cells = cells_of(geo(alice, "?scope=all"))
    assert cells == {reference_cell(*MILAN): 3, reference_cell(*ROME): 2}
    for point in (MILAN, ROME):
        assert distance_m(point, reference_cell(*point)) < CELL_SIZE_M


def test_neighbouring_cells_stay_apart(alice, bob, carol, db):
    far = (MILAN[0] + 0.012, MILAN[1])
    assert reference_cell(*far) != reference_cell(*MILAN)
    for point in (MILAN, far):
        seed(db, bob, point=point)
        seed(db, carol, point=point)
    assert set(cells_of(geo(alice, "?scope=all"))) == {reference_cell(*MILAN), reference_cell(*far)}


def test_sql_grid_matches_the_documented_one_across_latitudes(alice, bob, carol, db):
    rng = random.Random(7)
    points = [(rng.uniform(-80, 80), rng.uniform(-179, 179)) for _ in range(60)]
    points += [(89.99999, 10.0), (-89.99999, -10.0), (0.0, 0.0), (-0.0001, -0.0001)]
    for point in points:
        seed(db, bob, point=point)
        seed(db, carol, point=point)
    body = geo(alice, "?scope=all")
    expected = {}
    for point in points:
        centre = reference_cell(*point)
        expected[centre] = expected.get(centre, 0) + 2
    assert cells_of(body) == expected
    for lat, lng in cells_of(body):
        assert -90 <= lat <= 90 and -180 <= lng <= 180


def test_cell_centre_is_a_function_of_the_cell_alone():
    lat, lng = cell_center(10103, 1431)
    assert (lat, lng) == (round(10103.5 * CELL_LAT_DEG, 5), round(1431.5 * lng_step_deg(lat), 5))
    assert cell_center(20000, 0)[0] == 90.0
    assert abs(cell_center(0, 10**9)[1]) == 180.0


@pytest.mark.parametrize("home", ["casa", "ospite"])
def test_other_players_homes_are_left_out_entirely(alice, bob, carol, db, home):
    seed(db, bob, point=MILAN, location=home)
    seed(db, carol, point=MILAN, location=home)
    seed(db, bob, point=nearby(MILAN), location=home)
    assert geo(alice, "?scope=all")["cells"] == []
    assert geo(alice, "?scope=all&season=2026")["cells"] == []


def test_a_home_entry_does_not_count_towards_a_neighbouring_cell_threshold(alice, bob, carol, db):
    seed(db, bob, point=MILAN, location="lavoro")
    seed(db, carol, point=nearby(MILAN), location="casa")
    assert geo(alice, "?scope=all")["cells"] == []
    seed(db, carol, point=nearby(MILAN), location="pubblico")
    assert cells_of(geo(alice, "?scope=all")) == {reference_cell(*MILAN): 2}


def test_own_home_entries_stay_visible_to_their_owner(alice, db):
    seed(db, alice, point=MILAN, location="casa")
    seed(db, alice, point=ROME, location="ospite")
    body = geo(alice, "?scope=all")
    assert sorted(p["location"] for p in body["mine"]) == ["casa", "ospite"]
    assert body["cells"] == []


def test_a_cell_needs_two_distinct_players(alice, bob, carol, db):
    seed(db, bob, point=TURIN)
    assert geo(alice, "?scope=all")["cells"] == []
    for _ in range(4):
        seed(db, bob, point=nearby(TURIN))
    assert geo(alice, "?scope=all")["cells"] == []

    seed(db, carol, point=nearby(TURIN, 0.0001, 0.0001))
    assert cells_of(geo(alice, "?scope=all")) == {reference_cell(*TURIN): 6}


def test_the_callers_own_entries_never_prop_up_a_cell(alice, bob, carol, db):
    seed(db, alice, point=MILAN)
    seed(db, bob, point=nearby(MILAN))
    body = geo(alice, "?scope=all")
    assert body["cells"] == []
    assert len(body["mine"]) == 1

    seed(db, carol, point=nearby(MILAN, 0.0001, 0.0001))
    seed(db, alice, point=nearby(MILAN, 0.0002, 0.0001))
    assert cells_of(geo(alice, "?scope=all")) == {reference_cell(*MILAN): 2}
    assert len(geo(alice, "?scope=all")["mine"]) == 2
    assert cells_of(geo(bob, "?scope=all")) == {reference_cell(*MILAN): 3}


def test_deleted_and_coordinate_less_entries_do_not_count(alice, bob, carol, db):
    seed(db, bob, point=TURIN)
    seed(db, carol, point=nearby(TURIN), deleted=True)
    seed(db, carol, point=None)
    assert geo(alice, "?scope=all")["cells"] == []


def test_cells_are_per_season(alice, bob, carol, db):
    old = dt.datetime(2026, 5, 5, 12, 0, tzinfo=dt.UTC)
    seed(db, bob, point=ROME, year=2026, at=old)
    seed(db, carol, point=nearby(ROME), year=2026, at=old)
    assert geo(alice, "?scope=all")["cells"] == []
    assert cells_of(geo(alice, "?scope=all&season=2026")) == {reference_cell(*ROME): 2}


def test_former_members_leave_the_running_season_but_stay_in_archived_ones(alice, bob, carol, db):
    old = dt.datetime(2026, 5, 5, 12, 0, tzinfo=dt.UTC)
    seed(db, bob, point=ROME)
    seed(db, carol, point=nearby(ROME))
    seed(db, bob, point=ROME, year=2026, at=old)
    seed(db, carol, point=nearby(ROME), year=2026, at=old)
    assert cells_of(geo(alice, "?scope=all")) == {reference_cell(*ROME): 2}

    set_member(db, carol.user_id, False)
    assert geo(alice, "?scope=all")["cells"] == []
    assert cells_of(geo(alice, "?scope=all&season=2026")) == {reference_cell(*ROME): 2}


def test_cells_carry_no_time_identity_or_entry_data(alice, bob, carol, db):
    seed(db, bob, point=MILAN, note="top secret", tags=("segreto",), accuracy=12)
    seed(db, carol, point=nearby(MILAN), note="altro", note_private=True)
    body = geo(alice, "?scope=all")
    assert len(body["cells"]) == 1
    assert set(body["cells"][0]) == {"lat", "lng", "count"}
    serialized = raw(body)
    for needle in (
        "top secret",
        "segreto",
        "altro",
        str(bob.telegram_id),
        str(carol.telegram_id),
        "Bob",
        "Carol",
        "bob",
        "carol",
        "2027-03",
    ):
        assert needle not in serialized
    assert {"handle", "username", "first_name", "occurred_at", "user_id", "id"}.isdisjoint(
        keys_of(body["cells"])
    )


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
