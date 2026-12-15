import pytest
from fastapi.testclient import TestClient

from app.db import get_session
from app.main import create_app
from app.routes.deps_time import get_now
from tests.api.arena_support import (
    ROSTER,
    ROSTER_ENTRIES,
    ROSTER_TOTAL_G,
    TELEGRAM_ID,
    assert_no_internals,
    seed_roster,
)
from tests.api.conftest import JAN_2_2027
from tests.auth.helpers import FakeChecker, make_settings

ARENA_KEYS = {
    "season",
    "bucket",
    "leaderboard",
    "rank",
    "players",
    "podium_gap_kg",
    "rival",
    "chaser",
}
BUCKET_KEYS = {
    "total_kg",
    "target_kg",
    "progress",
    "entries",
    "players",
    "milestones",
    "milestones_reached",
    "milestones_total",
    "last_milestone",
    "next_milestone",
}
ROW_KEYS = {"rank", "user", "kg", "entries", "xp", "level", "share_pct", "is_me"}
PLAYER_KEYS = {"handle", "username", "first_name", "photo_url"}
RIVAL_KEYS = {"user", "rank", "kg", "gap_kg", "direction", "goal", "progress"}


def arena(client, auth, query="", telegram_id=TELEGRAM_ID):
    response = client.get(f"/arena{query}", headers=auth(telegram_id))
    assert response.status_code == 200, response.text
    return response.json()


def test_requires_authentication(client):
    for url in ("/arena", "/arena?season=2026", "/arena?season=1", "/arena/duel?opponent=x"):
        response = client.get(url)
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "tma"


def test_non_members_are_403(migrated_session, clock, auth):
    app = create_app(make_settings(), membership_checker=FakeChecker(False))
    app.dependency_overrides[get_session] = lambda: migrated_session
    app.dependency_overrides[get_now] = clock
    outsider = TestClient(app)
    assert outsider.get("/arena", headers=auth()).status_code == 403
    assert outsider.get("/arena/duel?opponent=x", headers=auth()).status_code == 403


def test_empty_season_has_an_empty_bucket_and_no_rank(client, auth):
    response = client.get("/arena", headers=auth())
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert set(body) == ARENA_KEYS
    assert set(body["bucket"]) == BUCKET_KEYS
    assert (body["season"], body["leaderboard"], body["rank"], body["players"]) == (
        2026,
        [],
        None,
        0,
    )
    assert (body["rival"], body["chaser"], body["podium_gap_kg"]) == (None, None, None)
    bucket = body["bucket"]
    assert (bucket["total_kg"], bucket["progress"], bucket["entries"], bucket["players"]) == (
        0.0,
        0.0,
        0,
        0,
    )
    assert (bucket["milestones_reached"], bucket["milestones_total"]) == (0, 10)
    assert bucket["last_milestone"] is None
    assert bucket["next_milestone"] == {
        "kg": 5.0,
        "label": "gatto",
        "emoji": "\U0001f431",
        "reached": False,
        "remaining_kg": 5.0,
    }


def test_the_mockup_scenario(client, auth, make_user, add_stats):
    seed_roster(make_user, add_stats)
    body = arena(client, auth)

    bucket = body["bucket"]
    assert bucket["total_kg"] == 429.95 == ROSTER_TOTAL_G / 1000
    assert (bucket["entries"], bucket["players"], bucket["target_kg"]) == (ROSTER_ENTRIES, 12, 1000)
    assert bucket["progress"] == pytest.approx(0.43, abs=1e-3)
    assert (bucket["milestones_reached"], bucket["milestones_total"]) == (5, 10)
    assert bucket["last_milestone"]["label"] == "motore"
    assert bucket["next_milestone"] == {
        "kg": 450.0,
        "label": "macchina",
        "emoji": "\U0001f697",
        "reached": False,
        "remaining_kg": 20.05,
    }
    ladder = bucket["milestones"]
    assert [m["kg"] for m in ladder] == sorted(m["kg"] for m in ladder)
    assert [m["label"] for m in ladder if m["reached"]] == [
        "gatto",
        "cane",
        "uomo",
        "maiale",
        "motore",
    ]

    rows = body["leaderboard"]
    assert [r["rank"] for r in rows] == list(range(1, 13))
    assert [r["kg"] for r in rows[:4]] == [92.02, 56.58, 54.72, 51.02]
    assert [r["entries"] for r in rows[:4]] == [476, 290, 241, 267]
    assert [r["share_pct"] for r in rows[:4]] == [21.4, 13.2, 12.7, 11.9]
    assert all(set(r) == ROW_KEYS and set(r["user"]) == PLAYER_KEYS for r in rows)
    assert [r["is_me"] for r in rows] == [r["rank"] == 4 for r in rows]
    assert rows[3]["user"]["username"] == "mario"
    assert rows[2]["user"] == {
        "handle": rows[2]["user"]["handle"],
        "username": None,
        "first_name": "Martina",
        "photo_url": None,
    }
    assert rows[3]["level"] == 267 * 10 // 100 + 1

    assert (body["rank"], body["players"], body["podium_gap_kg"]) == (4, 12, 3.7)
    rival, chaser = body["rival"], body["chaser"]
    assert set(rival) == RIVAL_KEYS == set(chaser)
    assert (rival["user"]["first_name"], rival["rank"], rival["gap_kg"]) == ("Martina", 3, 3.7)
    assert (rival["direction"], rival["goal"], rival["kg"]) == ("above", "podium", 54.72)
    assert rival["progress"] == pytest.approx(51.02 / 54.72, abs=1e-4)
    assert (chaser["user"]["username"], chaser["rank"], chaser["gap_kg"]) == ("delta", 5, 5.35)
    assert (chaser["direction"], chaser["goal"]) == ("below", "defend")


def test_handles_are_unique_opaque_and_not_derived_from_ids(client, auth, make_user, add_stats):
    users = seed_roster(make_user, add_stats)
    handles = [r["user"]["handle"] for r in arena(client, auth)["leaderboard"]]
    assert len(set(handles)) == 12
    assert {h for h in handles} == {str(u.handle) for u in users}
    assert not any(str(u.id) == h or str(u.telegram_id) in h for u in users for h in handles)


def test_nothing_internal_leaks(client, auth, make_user, add_stats):
    users = seed_roster(make_user, add_stats)
    body = arena(client, auth)
    assert_no_internals(body, telegram_ids=[u.telegram_id for u in users])


def test_ties_break_on_entries_then_xp_then_account_age(client, auth, make_user, add_stats):
    first = make_user(7_100_001, username="first")
    second = make_user(7_100_002, username="second")
    more_entries = make_user(7_100_003, username="entries")
    more_xp = make_user(7_100_004, username="xp")
    add_stats(first, total=5, weight_g=5000, xp=50)
    add_stats(second, total=5, weight_g=5000, xp=50)
    add_stats(more_entries, total=6, weight_g=5000, xp=10)
    add_stats(more_xp, total=5, weight_g=5000, xp=80)
    ranked = [(r["rank"], r["user"]["username"]) for r in arena(client, auth)["leaderboard"]]
    assert ranked == [(1, "entries"), (2, "xp"), (3, "first"), (4, "second")]
    assert arena(client, auth)["leaderboard"] == arena(client, auth)["leaderboard"]


def test_first_place_defends_against_the_one_below(client, auth, make_user, add_stats):
    seed_roster(
        make_user,
        add_stats,
        roster=[("mario", "Mario", 9000, 50), ("b", "B", 7500, 40), ("c", "C", 100, 1)],
    )
    body = arena(client, auth)
    assert body["rank"] == 1
    assert body["chaser"] is None
    assert body["podium_gap_kg"] is None
    rival = body["rival"]
    assert (rival["user"]["username"], rival["rank"], rival["gap_kg"]) == ("b", 2, 1.5)
    assert (rival["direction"], rival["goal"]) == ("below", "defend")
    assert rival["progress"] == pytest.approx(7500 / 9000, abs=1e-4)


def test_last_place_has_a_rival_and_no_chaser(client, auth, make_user, add_stats):
    seed_roster(
        make_user,
        add_stats,
        roster=[
            ("a", "A", 9000, 50),
            ("b", "B", 8000, 40),
            ("c", "C", 7000, 30),
            ("d", "D", 6000, 20),
            ("mario", "Mario", 100, 1),
        ],
    )
    body = arena(client, auth)
    assert (body["rank"], body["players"], body["chaser"]) == (5, 5, None)
    assert (body["rival"]["user"]["username"], body["rival"]["goal"]) == ("d", "overtake")
    assert body["rival"]["gap_kg"] == 5.9
    assert body["podium_gap_kg"] == 6.9


def test_second_place_aims_for_first_and_third_for_the_lead_of_nobody(
    client, auth, make_user, add_stats
):
    seed_roster(
        make_user,
        add_stats,
        roster=[("a", "A", 9000, 50), ("mario", "Mario", 8000, 40), ("c", "C", 100, 1)],
    )
    body = arena(client, auth)
    assert (body["rank"], body["rival"]["goal"], body["rival"]["gap_kg"]) == (2, "first_place", 1.0)
    assert (body["chaser"]["user"]["username"], body["chaser"]["gap_kg"]) == ("c", 7.9)


def test_a_lone_player_has_nobody_to_chase(client, auth, make_user, add_stats):
    seed_roster(make_user, add_stats, roster=[("mario", "Mario", 1800, 10)])
    body = arena(client, auth)
    assert (body["rank"], body["players"], body["rival"], body["chaser"]) == (1, 1, None, None)
    assert body["podium_gap_kg"] is None
    assert body["leaderboard"][0]["share_pct"] == 100.0


def test_equal_kg_leaves_a_zero_gap_to_the_one_above(client, auth, make_user, add_stats):
    seed_roster(make_user, add_stats, roster=[("a", "A", 5000, 30), ("mario", "Mario", 5000, 20)])
    body = arena(client, auth)
    assert (body["rank"], body["rival"]["gap_kg"], body["rival"]["progress"]) == (2, 0.0, 1.0)


def test_caller_without_entries_is_unranked_and_hidden(client, auth, make_user, add_stats):
    seed_roster(make_user, add_stats, roster=[r for r in ROSTER if r[0] != "mario"])
    body = arena(client, auth)
    assert (body["rank"], body["rival"], body["chaser"], body["podium_gap_kg"]) == (
        None,
        None,
        None,
        None,
    )
    assert body["players"] == 11
    assert not any(r["is_me"] for r in body["leaderboard"])


def test_only_current_members_with_entries_count(client, auth, make_user, add_stats):
    me = make_user(TELEGRAM_ID, username="mario")
    add_stats(me, total=3, weight_g=3000, xp=30)
    ghost = make_user(7_200_001, username="ghost")
    ghost.is_member = False
    add_stats(ghost, total=50, weight_g=90000, xp=500)
    empty = make_user(7_200_002, username="empty")
    add_stats(empty, total=0, weight_g=0, xp=0)
    make_user(7_200_003, username="nostats")
    body = arena(client, auth)
    assert [r["user"]["username"] for r in body["leaderboard"]] == ["mario"]
    assert (body["bucket"]["total_kg"], body["bucket"]["players"]) == (3.0, 1)


def test_the_bucket_caps_progress_and_completes_the_ladder(client, auth, make_user, add_stats):
    seed_roster(make_user, add_stats, roster=[("mario", "Mario", 1_200_000, 5000)])
    bucket = arena(client, auth)["bucket"]
    assert (bucket["progress"], bucket["milestones_reached"], bucket["next_milestone"]) == (
        1.0,
        10,
        None,
    )
    assert bucket["last_milestone"]["label"] == "balena"
    assert bucket["total_kg"] == 1200.0


def test_a_milestone_is_reached_exactly_at_its_weight(client, auth, make_user, add_stats):
    seed_roster(make_user, add_stats, roster=[("mario", "Mario", 5000, 28)])
    bucket = arena(client, auth)["bucket"]
    assert bucket["last_milestone"]["label"] == "gatto"
    assert bucket["next_milestone"]["label"] == "cane"
    assert bucket["next_milestone"]["remaining_kg"] == 25.0


def test_seasons_are_separate_and_archived_ones_stay_readable(
    client, auth, clock, make_user, add_stats
):
    seed_roster(make_user, add_stats, 2026)
    mine = make_user(7_300_001, username="newcomer")
    add_stats(mine, 2027, total=2, weight_g=2000, xp=20)
    clock.now = JAN_2_2027

    current = arena(client, auth)
    assert (current["season"], current["players"], current["bucket"]["total_kg"]) == (2027, 1, 2.0)
    assert current["rank"] is None

    archived = arena(client, auth, "?season=2026")
    assert (archived["season"], archived["players"], archived["rank"]) == (2026, 12, 4)
    assert archived["bucket"]["total_kg"] == 429.95
    assert arena(client, auth, "?season=2027") == current


def test_unknown_season_is_404(client, auth):
    response = client.get("/arena?season=2031", headers=auth())
    assert (response.status_code, response.json()) == (404, {"detail": "season_not_found"})


@pytest.mark.parametrize(
    "path", ["/arena", "/arena/duel?opponent=00000000-0000-0000-0000-000000000000&"]
)
@pytest.mark.parametrize("value", ["1999", "2101", "x", ""])
def test_out_of_range_season_is_422(client, auth, path, value):
    sep = "" if path.endswith("&") else "?"
    assert client.get(f"{path}{sep}season={value}", headers=auth()).status_code == 422


def test_openapi_declares_the_shared_season_bounds(client):
    for path in ("/arena", "/arena/duel"):
        operation = client.app.openapi()["paths"][path]["get"]
        (param,) = [p for p in operation["parameters"] if p["name"] == "season"]
        bounds = {
            b["minimum"]: b["maximum"]
            for b in param["schema"]["anyOf"]
            if b.get("type") == "integer"
        }
        assert bounds == {2000: 2100}


def test_users_see_the_same_table_with_their_own_marker(client, auth, make_user, add_stats):
    seed_roster(make_user, add_stats)
    mine = arena(client, auth)
    response = client.get("/arena", headers=auth(7_000_001, username="alfa", first_name="Alfa"))
    other = response.json()
    assert [r["user"] for r in mine["leaderboard"]] == [r["user"] for r in other["leaderboard"]]
    assert (mine["rank"], other["rank"]) == (4, 1)
    assert [r["rank"] for r in other["leaderboard"] if r["is_me"]] == [1]
    assert other["rival"]["user"]["username"] == "bravo"


def test_default_season_follows_the_clock(client, auth, clock, make_user, add_stats):
    seed_roster(make_user, add_stats, 2026)
    assert arena(client, auth)["season"] == 2026
    clock.now = JAN_2_2027
    assert arena(client, auth)["season"] == 2027


def test_arena_schemas_do_not_shadow_the_config_contract(client):
    # OpenAPI keys components by class name: a clash would silently rewrite /config's shape.
    schemas = client.app.openapi()["components"]["schemas"]
    assert set(schemas["BucketOut"]["properties"]) == {"target_kg", "milestones"}
    assert set(schemas["MilestoneOut"]["properties"]) == {"kg", "label", "emoji"}
    assert set(schemas["ArenaBucketOut"]["properties"]) == BUCKET_KEYS


def test_former_members_stay_in_archived_seasons_only(client, auth, clock, make_user, add_stats):
    me = make_user(TELEGRAM_ID, username="mario")
    add_stats(me, 2026, total=3, weight_g=3000, xp=30)
    add_stats(me, 2027, total=1, weight_g=1000, xp=10)
    gone = make_user(7_400_001, username="gone")
    gone.is_member = False
    add_stats(gone, 2026, total=9, weight_g=9000, xp=90)
    add_stats(gone, 2027, total=9, weight_g=9000, xp=90)
    clock.now = JAN_2_2027

    archived = arena(client, auth, "?season=2026")
    assert [r["user"]["username"] for r in archived["leaderboard"]] == ["gone", "mario"]
    assert archived["bucket"]["total_kg"] == 12.0
    current = arena(client, auth)
    assert [r["user"]["username"] for r in current["leaderboard"]] == ["mario"]
