import pytest

from tests.api.arena_support import TELEGRAM_ID, assert_no_internals, seed_roster
from tests.api.conftest import JAN_2_2027

DUEL_KEYS = {"season", "me", "opponent", "wins", "score", "gap_kg", "progress"}
SIDE_KEYS = {"user", "rank", "kg", "entries", "xp", "level", "streak_max"}
NOT_FOUND = {"detail": "opponent_not_found"}


def duel(client, auth, opponent, query="", telegram_id=TELEGRAM_ID, **profile):
    return client.get(
        f"/arena/duel?opponent={opponent}{query}", headers=auth(telegram_id, **profile)
    )


@pytest.fixture
def roster(make_user, add_stats):
    users = seed_roster(make_user, add_stats)
    return {u.first_name: u for u in users}


def test_duel_by_handle_on_the_mockup_scenario(client, auth, roster):
    response = duel(client, auth, roster["Martina"].handle)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert set(body) == DUEL_KEYS
    assert set(body["me"]) == set(body["opponent"]) == SIDE_KEYS
    assert body["season"] == 2026
    me, other = body["me"], body["opponent"]
    assert (me["user"]["username"], me["rank"], me["kg"], me["entries"]) == ("mario", 4, 51.02, 267)
    assert (other["user"]["first_name"], other["rank"], other["kg"], other["entries"]) == (
        "Martina",
        3,
        54.72,
        241,
    )
    assert other["user"]["handle"] == str(roster["Martina"].handle)
    assert (me["xp"], me["level"], me["streak_max"]) == (2670, 27, 4)
    assert (other["xp"], other["level"], other["streak_max"]) == (2410, 25, 3)
    assert body["wins"] == {"kg": "opponent", "entries": "me", "xp": "me", "streak_max": "me"}
    assert body["score"] == {"me": 3, "opponent": 1}
    assert body["gap_kg"] == 3.7
    assert body["progress"] == pytest.approx(51.02 / 54.72, abs=1e-4)
    assert_no_internals(body, telegram_ids=[u.telegram_id for u in roster.values()])


@pytest.mark.parametrize("token", ["alfa", "ALFA", "@alfa", "@Alfa"])
def test_duel_by_username_is_case_insensitive(client, auth, roster, token):
    body = duel(client, auth, token).json()
    assert body["opponent"]["user"]["username"] == "alfa"
    assert body["opponent"]["rank"] == 1


def test_users_without_a_username_are_reachable_by_handle_only(client, auth, roster):
    assert duel(client, auth, "Martina").status_code == 404
    assert duel(client, auth, roster["Gaia"].handle).status_code == 200


@pytest.mark.parametrize(
    "token",
    [
        "nobody",
        "@",
        "00000000-0000-0000-0000-000000000000",
        "' OR 1=1 --",
        "%00",
        "mario",
        "kilo%20",
    ],
)
def test_unknown_opponent_is_a_generic_404(client, auth, roster, token):
    response = duel(client, auth, token)
    assert (response.status_code, response.json()) == (404, NOT_FOUND)


def test_every_reason_for_not_finding_the_opponent_looks_the_same(
    client, auth, roster, make_user, add_stats
):
    roster["Kilo"].is_member = False
    left = roster["Kilo"]
    nodata = make_user(7_400_001, username="nodata")
    emptied = make_user(7_400_002, username="emptied")
    add_stats(emptied, total=0, weight_g=0, xp=0)
    other_season = make_user(7_400_003, username="elsewhere")
    add_stats(other_season, 2027, total=4, weight_g=720, xp=40)

    attempts = [
        "nobody",
        left.username,
        str(left.handle),
        nodata.username,
        str(nodata.handle),
        emptied.username,
        other_season.username,
        str(other_season.handle),
        "mario",
        str(roster["Mario"].handle),
    ]
    bodies = {duel(client, auth, a).content for a in attempts}
    statuses = {duel(client, auth, a).status_code for a in attempts}
    assert statuses == {404}
    assert len(bodies) == 1


def test_a_username_never_matches_a_former_member(client, auth, roster):
    roster["Alfa"].is_member = False
    assert duel(client, auth, "alfa").status_code == 404


def test_duel_without_opponent_is_422(client, auth):
    assert client.get("/arena/duel", headers=auth()).status_code == 422
    assert client.get("/arena/duel?opponent=", headers=auth()).status_code == 422
    assert client.get(f"/arena/duel?opponent={'x' * 65}", headers=auth()).status_code == 422


def test_ties_are_reported_as_ties(client, auth, make_user, add_stats):
    me = make_user(TELEGRAM_ID, username="mario")
    twin = make_user(7_500_001, username="twin")
    add_stats(me, total=10, weight_g=1800, xp=100, streak_max=3)
    add_stats(twin, total=10, weight_g=1800, xp=100, streak_max=3)
    body = duel(client, auth, "twin").json()
    assert body["wins"] == {"kg": "tie", "entries": "tie", "xp": "tie", "streak_max": "tie"}
    assert (body["score"], body["gap_kg"], body["progress"]) == ({"me": 0, "opponent": 0}, 0.0, 1.0)
    assert (body["me"]["rank"], body["opponent"]["rank"]) == (1, 2)


def test_caller_without_entries_duels_from_zero(client, auth, make_user, add_stats):
    make_user(TELEGRAM_ID, username="mario", first_name="Mario")
    champion = make_user(7_600_001, username="champ")
    add_stats(champion, total=7, weight_g=1260, xp=70, streak_max=2)
    body = duel(client, auth, "champ").json()
    me = body["me"]
    assert (me["rank"], me["kg"], me["entries"], me["xp"], me["streak_max"]) == (None, 0.0, 0, 0, 0)
    assert me["level"] == 1
    assert me["user"]["username"] == "mario"
    assert body["wins"] == {
        "kg": "opponent",
        "entries": "opponent",
        "xp": "opponent",
        "streak_max": "opponent",
    }
    assert body["score"] == {"me": 0, "opponent": 4}
    assert (body["gap_kg"], body["progress"]) == (1.26, 0.0)


def test_duel_on_an_archived_season(client, auth, clock, roster, make_user, add_stats):
    clock.now = JAN_2_2027
    assert duel(client, auth, "alfa").status_code == 404
    body = duel(client, auth, "alfa", "&season=2026").json()
    assert (body["season"], body["opponent"]["rank"], body["me"]["rank"]) == (2026, 1, 4)
    assert duel(client, auth, "alfa", "&season=2027").status_code == 404
    assert duel(client, auth, "alfa", "&season=2031").json() == {"detail": "season_not_found"}


def test_duel_ranks_match_the_arena_table(client, auth, roster):
    table = client.get("/arena", headers=auth()).json()["leaderboard"]
    for row in table:
        if row["is_me"]:
            continue
        body = duel(client, auth, row["user"]["handle"]).json()
        assert body["opponent"]["rank"] == row["rank"]
        assert body["opponent"]["kg"] == row["kg"]
        assert body["me"]["rank"] == 4


def test_duel_roster_is_the_same_for_everyone_but_the_viewpoint_flips(client, auth, roster):
    forward = duel(client, auth, roster["Bravo"].handle).json()
    backward = duel(
        client,
        auth,
        roster["Mario"].handle,
        telegram_id=7_000_002,
        username="bravo",
        first_name="Bravo",
    ).json()
    assert forward["me"] == backward["opponent"]
    assert forward["opponent"] == backward["me"]
    assert forward["score"] == {
        "me": backward["score"]["opponent"],
        "opponent": backward["score"]["me"],
    }
