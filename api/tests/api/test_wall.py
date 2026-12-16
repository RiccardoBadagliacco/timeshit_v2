import logging

import pytest

from app.awards import seasons as award_seasons
from tests.api.arena_support import assert_no_internals
from tests.api.conftest import JAN_2_2027
from tests.api.wall_support import ADMIN_TG, at, build_client, log

TOP_KEYS = {"season", "seasons", "as_of", "totals", "categories", "mvp"}
AWARD_KEYS = {"code", "title", "icon", "subtitle", "podium"}
ENTRY_KEYS = {"user", "value", "display", "detail"}
PLAYER_KEYS = {"handle", "username", "first_name", "photo_url"}
PUBLISHED_2026 = {
    "volume": ["trono_oro", "kg_totali", "trono_tappo"],
    "costanza": ["streak", "orologio_svizzero", "collezionista"],
    "consistenza": ["standard_oro", "re_palline", "roccia_pura", "idraulico"],
    "taglia": ["peso_massimo", "boss_xl", "minimalista"],
    "viaggi": ["passaporto", "globetrotter"],
}
PUBLISHED_ICONS = {
    "trono_oro": "crown",
    "kg_totali": "scale",
    "trono_tappo": "cork",
    "streak": "flame",
    "orologio_svizzero": "watch",
    "collezionista": "collection",
    "standard_oro": "sparkle",
    "re_palline": "pellets",
    "roccia_pura": "rock",
    "idraulico": "plunger",
    "peso_massimo": "heavy",
    "boss_xl": "bomb",
    "minimalista": "pinch",
    "passaporto": "passport",
    "globetrotter": "globe",
}


def test_unauthenticated_is_401_like_every_endpoint(client):
    for url in ("/wall", "/wall?season=2026", "/wall?season=1"):
        response = client.get(url)
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "tma"


def test_non_members_are_403_like_every_endpoint(migrated_session, clock, auth):
    outsider = build_client(migrated_session, clock, member=False)
    assert outsider.get("/wall", headers=auth(ADMIN_TG)).status_code == 403


@pytest.mark.parametrize(
    "query", ["", "?season=2026", "?season=2027", "?season=2031", "?season=1", "?season=abc"]
)
def test_non_admin_gets_the_unknown_route_404(client, auth, query):
    unknown = client.get("/no-such-route", headers=auth(4242))
    response = client.get(f"/wall{query}", headers=auth(4242))
    assert unknown.status_code == 404
    assert (response.status_code, response.content) == (404, unknown.content)
    assert dict(response.headers) == dict(unknown.headers)


def test_only_listed_telegram_ids_are_admin(migrated_session, clock, auth):
    web = build_client(migrated_session, clock, ADMIN_TELEGRAM_IDS="111, 222")
    assert web.get("/wall", headers=auth(333)).status_code == 404
    assert web.get("/wall", headers=auth(111)).status_code == 200
    assert web.get("/wall", headers=auth(222)).status_code == 200


def test_admin_flag_in_me(client, admin_client, auth):
    assert client.get("/me", headers=auth(4242)).json()["is_admin"] is False
    assert admin_client.get("/me", headers=auth(ADMIN_TG)).json()["is_admin"] is True
    assert admin_client.get("/me", headers=auth(4242)).json()["is_admin"] is False


def test_unknown_season_is_404_for_the_admin(admin_client, auth):
    response = admin_client.get("/wall?season=2031", headers=auth(ADMIN_TG))
    assert (response.status_code, response.json()) == (404, {"detail": "season_not_found"})


def test_season_outside_the_accepted_range_is_422_for_the_admin(admin_client, auth):
    assert admin_client.get("/wall?season=1999", headers=auth(ADMIN_TG)).status_code == 422


def test_season_without_an_award_set_is_404_and_leaves_the_list(
    admin_client, auth, wall, monkeypatch
):
    assert wall()["seasons"] == [2026, 2027]
    monkeypatch.setattr(award_seasons, "DEFAULT_AWARDS", None)
    response = admin_client.get("/wall?season=2027", headers=auth(ADMIN_TG))
    assert (response.status_code, response.json()) == (404, {"detail": "season_not_found"})
    assert wall("?season=2026")["seasons"] == [2026]


def test_seasons_lists_every_year_with_a_set_that_exists_in_the_db(wall, monkeypatch):
    monkeypatch.setitem(award_seasons.SEASON_AWARDS, 2040, award_seasons.SEASON_2026)
    monkeypatch.setattr(award_seasons, "DEFAULT_AWARDS", None)
    assert wall()["seasons"] == [2026]
    monkeypatch.setattr(award_seasons, "DEFAULT_AWARDS", award_seasons.SEASON_2026)
    assert wall("?season=2027")["seasons"] == [2026, 2027]


def test_exact_shape_and_published_categories(wall, migrated_session, make_user, auth):
    ann = make_user(7001, username="ann", first_name="Ann", photo_url="https://t.me/i/a.jpg")
    log(migrated_session, ann, at(2026, 12, 1, 8))
    response = wall()
    assert set(response) == TOP_KEYS
    assert {c["code"]: [a["code"] for a in c["awards"]] for c in response["categories"]} == (
        PUBLISHED_2026
    )
    assert [c["title"] for c in response["categories"]] == [
        "VOLUME",
        "COSTANZA",
        "CONSISTENZA",
        "TAGLIA",
        "VIAGGI",
    ]
    assert [c["icon"] for c in response["categories"]] == [
        "volume",
        "costanza",
        "consistenza",
        "taglia",
        "viaggi",
    ]
    assert {a["code"]: a["icon"] for c in response["categories"] for a in c["awards"]} == (
        PUBLISHED_ICONS
    )
    award = response["categories"][0]["awards"][0]
    assert set(award) == AWARD_KEYS
    assert (award["title"], award["icon"], award["subtitle"]) == (
        "Trono d'Oro",
        "crown",
        "log totali",
    )
    (place,) = award["podium"]
    (entry,) = place["entries"]
    assert place["rank"] == 1
    assert set(entry) == ENTRY_KEYS
    assert set(entry["user"]) == PLAYER_KEYS
    assert entry["user"]["photo_url"] == "https://t.me/i/a.jpg"
    assert (entry["value"], entry["display"], entry["detail"]) == (1.0, "1", [])


def test_response_is_never_cached_and_leaks_no_internals(
    admin_client, auth, migrated_session, make_user
):
    ann = make_user(7001, first_name="Ann")
    log(migrated_session, ann, at(2026, 12, 1, 8), lat=45.123456, lng=9.654321, country="IT")
    response = admin_client.get("/wall", headers=auth(ADMIN_TG))
    assert response.headers["cache-control"] == "no-store"
    assert_no_internals(response.json(), telegram_ids=[7001, ADMIN_TG])
    assert "45.123456" not in response.text and "9.654321" not in response.text


def test_no_telegram_id_or_coordinates_reach_the_logs(
    admin_client, client, auth, migrated_session, make_user, caplog
):
    ann = make_user(7001, first_name="Ann")
    log(migrated_session, ann, at(2026, 12, 1, 8), lat=45.123456, lng=9.654321, country="IT")
    with caplog.at_level(logging.DEBUG):
        admin_client.get("/wall", headers=auth(ADMIN_TG))
        admin_client.get("/wall?season=2031", headers=auth(ADMIN_TG))
        admin_client.get("/me", headers=auth(ADMIN_TG))
        client.get("/wall", headers=auth(4242))
    logged = " ".join(r.getMessage() for r in caplog.records)
    for needle in (str(ADMIN_TG), "7001", "45.123456", "9.654321"):
        assert needle not in logged


def test_empty_season_has_empty_podiums_and_no_mvp(wall):
    body = wall("?season=2027")
    assert (body["season"], body["as_of"], body["mvp"]) == (2027, None, None)
    assert body["totals"] == {"logs": 0, "kg": 0.0, "players": 0}
    awards = [a for c in body["categories"] for a in c["awards"]]
    assert len(awards) == 15
    assert all(a["podium"] == [] for a in awards)


def test_default_season_is_the_current_one(wall, clock):
    assert wall()["season"] == 2026
    clock.now = JAN_2_2027
    assert wall()["season"] == 2027


def test_totals_and_as_of_count_live_entries_of_the_season(wall, migrated_session, make_user):
    ann, bea, dan = make_user(7001, first_name="Ann"), make_user(7002), make_user(7003)
    log(migrated_session, ann, at(2026, 12, 1, 8), weight_g=1500)
    log(migrated_session, ann, at(2026, 12, 3, 8), weight_g=2500)
    log(migrated_session, bea, at(2026, 12, 2, 8), weight_g=1250)
    log(migrated_session, bea, at(2026, 12, 9, 8), weight_g=999, deleted=True)
    log(migrated_session, dan, at(2026, 12, 20, 8), deleted=True)
    log(migrated_session, ann, at(2027, 1, 5, 8), year=2027, weight_g=77_000)
    body = wall()
    assert body["totals"] == {"logs": 3, "kg": 5.25, "players": 2}
    assert body["as_of"] == "2026-12-03"
    assert wall("?season=2027")["totals"] == {"logs": 1, "kg": 77.0, "players": 1}


def test_as_of_is_the_local_day_of_the_last_log(wall, migrated_session, make_user):
    ann = make_user(7001)
    log(migrated_session, ann, at(2026, 12, 14, 0, 30))
    assert wall()["as_of"] == "2026-12-14"


def test_players_include_former_members(wall, migrated_session, make_user):
    ann = make_user(7001, first_name="Ann")
    ann.is_member = False
    migrated_session.flush()
    log(migrated_session, ann, at(2026, 12, 1, 8))
    body = wall()
    assert body["totals"]["players"] == 1
    assert body["mvp"]["user"]["first_name"] == "Ann"
