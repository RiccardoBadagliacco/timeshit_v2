import datetime as dt
import json
from datetime import UTC, datetime

import pytest
from sqlalchemy import text

from app.models import AppUser
from app.services import stats as svc
from app.services.seasons import season_by_year
from tests.api.arena_support import assert_no_internals
from tests.api.bulletin_support import add_city, at, log
from tests.api.conftest import JAN_2_2027
from tests.api.wall_support import build_client
from tests.services.metro_support import CIACULLI, CINISI, MILANO, PALERMO, add_geo_cities

D = dt.date
CALLER_TG, LUIGI_TG, ANNA_TG = 4242, 777123, 888456
TOP_KEYS = {
    "season",
    "as_of",
    "totals",
    "players",
    "consistency",
    "size",
    "location",
    "shape",
    "by_hour",
    "by_weekday",
    "by_month",
    "countries",
    "cities",
    "records",
}
PLAYER_KEYS = {"handle", "username", "first_name", "photo_url"}
SECRET_NOTE = "nota segretissima"


@pytest.fixture
def stats(client, auth):
    def fetch(query: str = "", telegram_id: int = CALLER_TG) -> dict:
        response = client.get(f"/stats{query}", headers=auth(telegram_id))
        assert response.status_code == 200, response.text
        return response.json()

    return fetch


@pytest.fixture
def mario(make_user):
    return make_user(CALLER_TG, username="mario", first_name="Mario")


@pytest.fixture
def luigi(make_user):
    return make_user(LUIGI_TG, username="luigi", first_name="Luigi")


@pytest.fixture
def anna(make_user):
    return make_user(ANNA_TG, first_name="Anna")


@pytest.fixture
def group(migrated_session, mario, luigi, anna, add_stats):
    """Three players, eight live logs in four local days; Monday 30 Nov to Thursday 3 Dec 2026."""
    s = migrated_session
    add_geo_cities(s, (PALERMO, CIACULLI, CINISI, MILANO))
    add_stats(mario, 2026, total=4, weight_g=1100, streak_max=5)
    add_stats(luigi, 2026, total=3, weight_g=400, streak_max=2)
    add_stats(anna, 2026, total=1, weight_g=150, streak_max=1)

    log(s, mario, at(2026, 11, 30, 5, 12), weight_g=200, country="IT", city_id=CIACULLI[0])
    log(s, mario, at(2026, 12, 1, 8, 0), weight_g=200)
    third = log(s, mario, at(2026, 12, 1, 13, 0), consistency="dura", size="grande", weight_g=300)
    third.location = "lavoro"
    log(
        s, mario, at(2026, 12, 1, 19, 0), size="boss", weight_g=400, country="IT", city_id=CINISI[0]
    )
    log(
        s,
        luigi,
        at(2026, 12, 1, 9, 0),
        consistency="morbida",
        size="piccola",
        shape="serpente",
        weight_g=100,
        country="IT",
        city_id=MILANO[0],
    )
    log(s, luigi, at(2026, 12, 2, 3, 40), weight_g=200)
    # 23:30 UTC in winter is 00:30 of the next day in Rome.
    log(
        s,
        luigi,
        datetime(2026, 12, 2, 23, 30, tzinfo=UTC),
        consistency="dura",
        size="piccola",
        shape="palline",
        weight_g=100,
    )
    last = log(
        s,
        anna,
        at(2026, 12, 3, 12, 0),
        consistency="liquida",
        shape="serpente",
        weight_g=150,
        country="DE",
    )
    last.location = "lavoro"

    # None of these may show: a deleted log, another season, a log of someone who left the group.
    log(s, mario, at(2026, 12, 1, 4, 50), weight_g=999, country="FR", deleted=True)
    log(s, mario, at(2027, 1, 5, 12, 0), weight_g=777, country="ES")
    leaver = AppUser(telegram_id=999001, first_name="Ex", is_member=False)
    s.add(leaver)
    s.flush()
    log(s, leaver, at(2026, 12, 2, 12, 0), weight_g=555, country="PT")
    return s


def test_unauthenticated_is_401_like_every_endpoint(client):
    for url in ("/stats", "/stats?season=2026", "/stats?season=1"):
        response = client.get(url)
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "tma"


def test_non_members_are_403_like_every_endpoint(migrated_session, clock, auth):
    outsider = build_client(migrated_session, clock, member=False)
    assert outsider.get("/stats", headers=auth(CALLER_TG)).status_code == 403


def test_unknown_season_is_404_and_out_of_range_is_422(client, auth):
    response = client.get("/stats?season=2031", headers=auth())
    assert (response.status_code, response.json()) == (404, {"detail": "season_not_found"})
    assert client.get("/stats?season=1999", headers=auth()).status_code == 422
    assert client.get("/stats?season=abc", headers=auth()).status_code == 422


def test_empty_season_is_zeros_and_empty_lists(mario, stats):
    body = stats()
    assert set(body) == TOP_KEYS
    assert body["season"] == 2026
    assert body["as_of"] is None
    assert body["totals"] == {
        "logs": 0,
        "kg": 0,
        "players": 0,
        "active_days": 0,
        "logs_per_day": 0,
        "avg_weight_g": 0,
    }
    for key in ("players", "consistency", "size", "location", "shape"):
        assert body[key] == []
    for key in ("by_month", "countries", "cities", "records"):
        assert body[key] == []
    assert body["by_hour"] == [0] * 24
    assert body["by_weekday"] == [0] * 7


def test_the_default_season_is_the_current_one(group, stats):
    assert stats()["season"] == 2026
    assert stats("?season=2026") == stats()
    assert stats("?season=2027")["totals"]["logs"] == 1


def test_totals_count_live_logs_of_the_season_only(group, stats):
    body = stats()
    days_so_far = (D(2026, 12, 14) - D(2026, 1, 1)).days + 1
    assert body["as_of"] == "2026-12-03"
    assert body["totals"] == {
        "logs": 8,
        "kg": 1.65,
        "players": 3,
        "active_days": 4,
        "logs_per_day": round(8 / days_so_far, 2),
        "avg_weight_g": 206,
    }


def test_players_are_ordered_by_logs_with_their_share(group, stats):
    players = stats()["players"]
    assert [p["user"]["first_name"] for p in players] == ["Mario", "Luigi", "Anna"]
    assert [(p["logs"], p["kg"], p["share_pct"]) for p in players] == [
        (4, 1.1, 50.0),
        (3, 0.4, 37.5),
        (1, 0.15, 12.5),
    ]
    assert [p["normal_pct"] for p in players] == [75.0, 33.3, 0.0]
    assert [p["streak_max"] for p in players] == [5, 2, 1]
    assert [p["last_log"] for p in players] == ["2026-12-01", "2026-12-03", "2026-12-03"]
    days_so_far = (D(2026, 12, 14) - D(2026, 1, 1)).days + 1
    assert players[0]["logs_per_day"] == round(4 / days_so_far, 2)
    assert set(players[0]["user"]) == PLAYER_KEYS


def test_players_with_the_same_logs_are_ordered_by_kg(migrated_session, mario, luigi, stats):
    log(migrated_session, mario, at(2026, 12, 1, 8, 0), weight_g=100)
    log(migrated_session, luigi, at(2026, 12, 1, 9, 0), weight_g=300)
    assert [p["user"]["first_name"] for p in stats()["players"]] == ["Luigi", "Mario"]


def test_distributions_are_most_used_first_and_shape_skips_logs_without_one(group, stats):
    body = stats()
    assert [(d["code"], d["count"], d["pct"]) for d in body["consistency"]] == [
        ("normale", 4, 50.0),
        ("dura", 2, 25.0),
        ("liquida", 1, 12.5),
        ("morbida", 1, 12.5),
    ]
    assert [(d["code"], d["count"]) for d in body["size"]] == [
        ("media", 4),
        ("piccola", 2),
        ("boss", 1),
        ("grande", 1),
    ]
    assert [(d["code"], d["count"], d["pct"]) for d in body["location"]] == [
        ("casa", 6, 75.0),
        ("lavoro", 2, 25.0),
    ]
    assert [(d["code"], d["count"], d["pct"]) for d in body["shape"]] == [
        ("serpente", 2, 66.7),
        ("palline", 1, 33.3),
    ]


def test_hours_are_local_time(group, stats):
    by_hour = stats()["by_hour"]
    assert len(by_hour) == 24
    # The 23:30 UTC log of 2 December is hour 0 of 3 December in Rome, not hour 23.
    assert by_hour[0] == 1
    assert by_hour[23] == 0
    assert {h: n for h, n in enumerate(by_hour) if n} == {
        0: 1,
        3: 1,
        5: 1,
        8: 1,
        9: 1,
        12: 1,
        13: 1,
        19: 1,
    }


def test_weekdays_are_local_days_starting_on_monday(group, stats):
    # Mon 30 Nov: 1, Tue 1 Dec: 4, Wed 2 Dec: 1, Thu 3 Dec: 2 (the 00:30 log and Anna's).
    assert stats()["by_weekday"] == [1, 4, 1, 2, 0, 0, 0]


def test_by_month_fills_the_quiet_months_between_the_first_and_the_last(group, mario, stats):
    log(group, mario, at(2026, 9, 10, 10, 0), weight_g=500)
    assert stats()["by_month"] == [
        {"month": "2026-09", "logs": 1, "kg": 0.5},
        {"month": "2026-10", "logs": 0, "kg": 0},
        {"month": "2026-11", "logs": 1, "kg": 0.2},
        {"month": "2026-12", "logs": 7, "kg": 1.45},
    ]


def test_months_follow_the_local_calendar(migrated_session, mario, stats):
    # 31 Dec 23:30 UTC is already 1 January in Rome.
    log(migrated_session, mario, datetime(2026, 12, 31, 23, 30, tzinfo=UTC), year=2027)
    assert stats("?season=2027")["by_month"] == [{"month": "2027-01", "logs": 1, "kg": 0.18}]


def test_countries_are_most_logs_first(group, stats):
    assert stats()["countries"] == [{"code": "IT", "count": 3}, {"code": "DE", "count": 1}]


def test_cities_fold_suburbs_into_their_metro(group, stats):
    assert stats()["cities"] == [
        {"name": "Palermo", "country_code": "IT", "count": 2},
        {"name": "Milano", "country_code": "IT", "count": 1},
    ]


def test_only_the_top_ten_cities_are_listed(migrated_session, mario, stats):
    rows = [(9_000_000 + n, f"Town {n:02d}", None, "IT", 40.0 + n, 5.0, 200_000) for n in range(12)]
    add_geo_cities(migrated_session, rows)
    for n, (gid, *_) in enumerate(rows):
        for _ in range(n + 1):
            log(migrated_session, mario, at(2026, 12, 1, 8, n), city_id=gid, country="IT")
    cities = stats()["cities"]
    assert len(cities) == 10
    assert [c["count"] for c in cities] == list(range(12, 2, -1))


def test_records(group, stats):
    records = {r["code"]: r for r in stats()["records"]}
    assert [r["code"] for r in stats()["records"]] == [
        "most_in_a_day",
        "group_best_day",
        "best_month",
        "earliest",
        "latest",
        "longest_streak",
    ]
    mario, luigi = records["most_in_a_day"]["user"], records["latest"]["user"]
    assert (mario["first_name"], luigi["first_name"]) == ("Mario", "Luigi")

    def shown(code):
        r = records[code]
        return r["value"], r["display"], r["date"]

    assert shown("most_in_a_day") == (3, "3", "2026-12-01")
    assert shown("group_best_day") == (4, "4", "2026-12-01")
    assert shown("best_month") == (7, "7", "2026-12-01")
    assert shown("earliest") == (312, "05:12", "2026-11-30")
    assert records["earliest"]["user"]["first_name"] == "Mario"
    assert shown("latest") == (220, "03:40", "2026-12-02")
    assert shown("longest_streak") == (5, "5", None)
    assert records["longest_streak"]["user"]["first_name"] == "Mario"
    assert records["group_best_day"]["user"] is None
    assert records["best_month"]["user"] is None


def test_a_late_night_log_is_the_latest_and_never_the_earliest(migrated_session, mario, stats):
    log(migrated_session, mario, at(2026, 12, 1, 23, 30))
    log(migrated_session, mario, at(2026, 12, 2, 0, 10))
    log(migrated_session, mario, at(2026, 12, 3, 4, 59))
    log(migrated_session, mario, at(2026, 12, 4, 5, 0))
    log(migrated_session, mario, at(2026, 12, 5, 11, 59))
    records = {r["code"]: r for r in stats()["records"]}
    assert (records["latest"]["display"], records["latest"]["date"]) == ("04:59", "2026-12-03")
    assert (records["earliest"]["display"], records["earliest"]["date"]) == ("05:00", "2026-12-04")


def test_record_ties_go_to_the_first_day(migrated_session, mario, luigi, stats):
    for day in (3, 1, 2):
        log(migrated_session, mario, at(2026, 12, day, 6, 0))
        log(migrated_session, mario, at(2026, 12, day, 18, 0))
    records = {r["code"]: r for r in stats()["records"]}
    assert records["most_in_a_day"]["date"] == "2026-12-01"
    assert records["group_best_day"]["date"] == "2026-12-01"
    assert records["earliest"]["date"] == "2026-12-01"
    assert "longest_streak" not in records


def test_best_month_is_the_busiest_and_dated_on_its_first_day(migrated_session, mario, stats):
    log(migrated_session, mario, at(2026, 3, 9, 8, 0))
    log(migrated_session, mario, at(2026, 3, 20, 8, 0))
    log(migrated_session, mario, at(2026, 8, 9, 8, 0))
    record = next(r for r in stats()["records"] if r["code"] == "best_month")
    assert (record["value"], record["date"]) == (2, "2026-03-01")


def test_deleted_logs_and_other_seasons_do_not_count(migrated_session, mario, stats):
    log(migrated_session, mario, at(2026, 12, 1, 8, 0), country="IT")
    log(migrated_session, mario, at(2026, 12, 1, 9, 0), country="FR", deleted=True)
    log(migrated_session, mario, at(2027, 1, 5, 9, 0), country="ES")
    body = stats()
    assert body["totals"]["logs"] == 1
    assert body["countries"] == [{"code": "IT", "count": 1}]
    assert body["by_hour"][9] == 0
    assert stats("?season=2027")["countries"] == [{"code": "ES", "count": 1}]


def test_players_who_left_are_hidden_while_the_season_runs_and_kept_once_archived(
    group, clock, stats
):
    assert "PT" not in {c["code"] for c in stats()["countries"]}
    assert stats()["totals"]["players"] == 3
    clock.now = JAN_2_2027
    archived = stats("?season=2026")
    assert archived["totals"]["players"] == 4
    assert archived["totals"]["logs"] == 9
    assert {"code": "PT", "count": 1} in archived["countries"]


def test_the_response_carries_no_notes_coordinates_or_telegram_ids(
    group, mario, luigi, anna, stats, clock
):
    entry = log(
        group,
        mario,
        at(2026, 12, 2, 8, 0),
        lat=45.4642,
        lng=9.1895,
        city_id=MILANO[0],
        country="IT",
    )
    entry.note = SECRET_NOTE
    entry.tags = ["segreto"]
    group.flush()
    body = stats()
    assert_no_internals(body, telegram_ids=(CALLER_TG, LUIGI_TG, ANNA_TG))
    raw = json.dumps(body)
    for leak in (SECRET_NOTE, "segreto", "45.4642", "9.1895", "public_id", "legacy"):
        assert leak not in raw
    assert set(body["players"][0]["user"]) == PLAYER_KEYS


@pytest.fixture
def busy_year(migrated_session, make_user):
    def seed(players: int, per_player: int) -> None:
        add_city(migrated_session, 3173435, "Milan", "IT", name_it="Milano", population=1_371_498)
        add_city(migrated_session, 6541300, "Ciaculli", "IT", lat=38.0833, lng=13.4167)
        season = season_by_year(migrated_session, 2026)
        for n in range(players):
            user = make_user(5_000_000 + n, first_name=f"P{n}")
            migrated_session.execute(
                text(
                    "INSERT INTO poop_entry (user_id, season_id, occurred_at, consistency, size,"
                    " shape, location, xp_awarded, weight_g, city_id, country_code) "
                    "SELECT :uid, :sid, timestamptz '2026-01-01 00:00+01'"
                    " + g * interval '3 hours 30 min',"
                    " (ARRAY['normale','dura','morbida','liquida'])[1 + g % 4],"
                    " (ARRAY['piccola','media','grande','boss'])[1 + g % 4],"
                    " CASE WHEN g % 3 = 0 THEN 'serpente' END, 'casa', 20, 180,"
                    " CASE WHEN g % 10 = 0 THEN 3173435 WHEN g % 10 = 5 THEN 6541300 END,"
                    " CASE WHEN g % 5 = 0 THEN 'IT' END "
                    "FROM generate_series(1, :n) g"
                ),
                {"uid": user.id, "sid": season.id, "n": per_player},
            )
        migrated_session.flush()

    return seed


def test_a_busy_year_costs_a_handful_of_queries(busy_year, migrated_session, clock, sql_log):
    busy_year(2, 2300)
    season = season_by_year(migrated_session, 2026)
    sql_log.clear()
    out = svc.stats(migrated_session, season, clock.now)
    assert len(sql_log) <= 10
    assert out.totals.logs == 4600
    assert out.totals.kg == 4600 * 180 / 1000
    assert sum(out.by_hour) == sum(out.by_weekday) == 4600
    assert sum(m.logs for m in out.by_month) == 4600
    assert [(c.name, c.count) for c in out.cities] == [("Ciaculli", 460), ("Milano", 460)]
    assert len(out.records) == 5


def test_the_query_count_does_not_grow_with_the_group(busy_year, migrated_session, clock, sql_log):
    busy_year(12, 200)
    clock.now = JAN_2_2027
    season = season_by_year(migrated_session, 2026)
    sql_log.clear()
    out = svc.stats(migrated_session, season, clock.now)
    assert len(sql_log) <= 11
    assert len(out.players) == 12
