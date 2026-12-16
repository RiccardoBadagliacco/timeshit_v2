import datetime as dt

import pytest
from sqlalchemy import text

from app.gamification import load_season_config
from app.models import UserAchievement
from app.services import bulletin as svc
from app.services.season_catalog import ensure_season_catalog
from app.services.seasons import season_by_year
from tests.api.arena_support import assert_no_internals
from tests.api.bulletin_support import add_city, at, log
from tests.api.conftest import JAN_2_2027
from tests.services.metro_support import (
    AGRIGENTO,
    CIACULLI,
    CINISI,
    LISSONE,
    MENFI,
    MILANO,
    PALERMO,
    add_geo_cities,
)

THURSDAY = at(2026, 12, 17, 13, 0)
D = dt.date


@pytest.fixture
def me(make_user):
    return make_user(4242, username="mario", first_name="Mario")


@pytest.fixture
def other(make_user):
    return make_user(5151, username="luigi", first_name="Luigi")


@pytest.fixture
def bulletin(client, auth):
    def fetch(query: str = "", telegram_id: int = 4242) -> dict:
        response = client.get(f"/bulletin{query}", headers=auth(telegram_id))
        assert response.status_code == 200, response.text
        return response.json()

    return fetch


@pytest.fixture
def week(migrated_session, me, clock):
    """Thursday 17 Dec 2026, 13:00: Monday and Wednesday logged, Tuesday missed, today empty."""
    clock.now = THURSDAY
    log(migrated_session, me, at(2026, 12, 13, 8, 0))
    log(migrated_session, me, at(2026, 12, 14, 7, 0))
    log(migrated_session, me, at(2026, 12, 14, 18, 30))
    log(migrated_session, me, at(2026, 12, 16, 9, 0), consistency="morbida")
    return migrated_session


def test_regularity_combines_coverage_timing_and_normal(week, bulletin):
    body = bulletin()
    assert body["regularity"] == {
        "score": 67,
        "week_from": "2026-12-14",
        "week_to": "2026-12-17",
        "entries": 3,
        "active_days": 2,
        "days_counted": 3,
        "coverage": 0.6667,
        "timing": 0.6647,
        "normal": 0.6667,
    }
    assert body["streak"]["last_gap"] == "2026-12-15"
    assert (body["totals"]["entries"], body["totals"]["active_days"]) == (4, 3)


def test_today_is_counted_once_it_has_an_entry(week, me, bulletin):
    log(week, me, at(2026, 12, 17, 8, 0))
    assert bulletin()["regularity"] == {
        "score": 74,
        "week_from": "2026-12-14",
        "week_to": "2026-12-17",
        "entries": 4,
        "active_days": 3,
        "days_counted": 4,
        "coverage": 0.75,
        "timing": 0.7271,
        "normal": 0.75,
    }


def test_an_empty_today_is_not_a_gap(migrated_session, me, bulletin, clock):
    clock.now = THURSDAY
    for day in (14, 15, 16):
        log(migrated_session, me, at(2026, 12, day, 8, 0))
    body = bulletin()
    assert body["streak"]["last_gap"] is None
    assert (body["regularity"]["days_counted"], body["regularity"]["coverage"]) == (3, 1.0)
    assert body["regularity"]["score"] == 100


def test_a_monday_with_no_logs_has_no_score_yet(migrated_session, me, bulletin):
    log(migrated_session, me, at(2026, 12, 11, 8, 0))
    log(migrated_session, me, at(2026, 12, 13, 8, 0))
    body = bulletin()
    assert body["regularity"] == {
        "score": None,
        "week_from": "2026-12-14",
        "week_to": "2026-12-14",
        "entries": 0,
        "active_days": 0,
        "days_counted": 0,
        "coverage": 0.0,
        "timing": 0.0,
        "normal": None,
    }
    assert body["streak"]["last_gap"] is None
    assert body["totals"]["entries"] == 2

    log(migrated_session, me, at(2026, 12, 14, 7, 0))
    regularity = bulletin()["regularity"]
    assert (regularity["days_counted"], regularity["coverage"], regularity["normal"]) == (1, 1, 1)
    assert (regularity["timing"], regularity["score"]) == (1.0, 100)


@pytest.mark.parametrize(
    ("first", "second", "timing"),
    [
        ((7, 0), (9, 0), 0.6647),
        ((7, 0), (7, 0), 1.0),
        ((23, 50), (0, 10), 0.9444),
        ((0, 0), (12, 0), 0.0),
        ((3, 0), (15, 0), 0.0),
    ],
)
def test_timing_is_the_circular_spread_of_the_first_entries(
    migrated_session, me, bulletin, clock, first, second, timing
):
    clock.now = THURSDAY
    log(migrated_session, me, at(2026, 12, 14, *first))
    log(migrated_session, me, at(2026, 12, 15, *second))
    assert bulletin()["regularity"]["timing"] == timing


def test_timing_looks_at_the_first_entry_of_each_day_only(migrated_session, me, bulletin, clock):
    clock.now = THURSDAY
    log(migrated_session, me, at(2026, 12, 14, 22, 0))
    log(migrated_session, me, at(2026, 12, 14, 7, 0))
    log(migrated_session, me, at(2026, 12, 15, 7, 0))
    assert bulletin()["regularity"]["timing"] == 1.0


def test_timing_reads_the_clock_in_rome_in_summer_too(migrated_session, me, bulletin, clock):
    clock.now = at(2026, 7, 16, 13, 0)
    log(migrated_session, me, at(2026, 7, 13, 7, 0))
    log(migrated_session, me, at(2026, 7, 14, 9, 0))
    assert bulletin()["regularity"]["timing"] == 0.6647


def test_normal_ignores_entries_without_a_known_consistency(migrated_session, me, bulletin, clock):
    clock.now = THURSDAY
    log(migrated_session, me, at(2026, 12, 14, 8, 0))
    log(migrated_session, me, at(2026, 12, 15, 8, 0), consistency="dura")
    log(migrated_session, me, at(2026, 12, 16, 8, 0), consistency="boh")
    assert bulletin()["regularity"]["normal"] == 0.5


def test_the_first_week_of_a_season_starts_on_its_first_day(migrated_session, me, bulletin, clock):
    clock.now = JAN_2_2027
    log(migrated_session, me, at(2026, 12, 29, 8, 0))
    log(migrated_session, me, at(2027, 1, 1, 9, 0))
    body = bulletin()
    assert (body["period_from"], body["period_to"], body["days_in_period"]) == (
        "2027-01-01",
        "2027-01-02",
        2,
    )
    assert body["regularity"]["week_from"] == "2027-01-01"
    assert (body["regularity"]["days_counted"], body["regularity"]["score"]) == (1, 100)
    assert body["totals"]["entries"] == 1


def test_an_active_season_ends_its_period_today(bulletin, me, migrated_session):
    body = bulletin()
    assert body["season"] == 2026
    assert (body["period_from"], body["period_to"], body["days_in_period"]) == (
        "2026-01-01",
        "2026-12-14",
        348,
    )
    assert body["totals"]["per_day"] == 0.0
    assert body["peak_hour"] is None and body["peak_window"] is None


def test_an_archived_season_ends_where_the_group_stopped(
    migrated_session, me, other, bulletin, clock
):
    clock.now = JAN_2_2027
    log(migrated_session, me, at(2026, 12, 10, 8, 0))
    log(migrated_session, other, at(2026, 12, 14, 9, 0))
    log(migrated_session, other, at(2026, 12, 20, 9, 0), deleted=True)
    log(migrated_session, other, at(2027, 1, 1, 9, 0))
    body = bulletin("?season=2026")
    assert (body["period_from"], body["period_to"], body["days_in_period"]) == (
        "2026-01-01",
        "2026-12-14",
        348,
    )
    assert body["totals"]["entries"] == 1
    regularity = body["regularity"]
    assert (regularity["week_from"], regularity["week_to"]) == ("2026-12-14", "2026-12-14")
    # The group's last day is over: an empty one is a missed day, not a day still to come.
    assert (regularity["days_counted"], regularity["score"]) == (1, 0)
    assert bulletin("?season=2026")["streak"]["last_gap"] == "2026-12-14"

    log(migrated_session, me, at(2026, 12, 14, 7, 0))
    regularity = bulletin("?season=2026")["regularity"]
    assert (regularity["days_counted"], regularity["score"]) == (1, 100)


def test_an_archived_season_nobody_played_ends_on_new_years_eve(bulletin, me, clock):
    clock.now = JAN_2_2027
    body = bulletin("?season=2026")
    assert (body["period_to"], body["days_in_period"]) == ("2026-12-31", 365)
    assert body["regularity"]["week_from"] == "2026-12-28"
    assert body["regularity"]["days_counted"] == 4
    assert body["streak"]["last_gap"] == "2026-12-31"


def test_totals_come_from_the_entry_columns(migrated_session, me, bulletin, clock):
    clock.now = at(2026, 1, 10, 12, 0)
    log(migrated_session, me, at(2026, 1, 2, 8, 0), weight_g=100, xp=31)
    log(migrated_session, me, at(2026, 1, 2, 9, 0), weight_g=250, xp=45)
    log(migrated_session, me, at(2026, 1, 3, 8, 0), weight_g=350, xp=20)
    log(migrated_session, me, at(2026, 1, 3, 9, 0), weight_g=0, xp=0)
    log(migrated_session, me, at(2026, 1, 3, 10, 0), weight_g=100, xp=2, deleted=True)
    log(migrated_session, me, at(2026, 1, 5, 8, 0), weight_g=300, xp=4)
    totals = bulletin()["totals"]
    assert totals == {
        "entries": 5,
        "active_days": 3,
        "per_day": 0.5,
        "weight_g": 1000,
        "weight_per_entry_g": 200.0,
        "xp": 100,
        "xp_per_entry": 20.0,
        "max_in_day": 2,
        "max_in_day_date": "2026-01-02",
    }


def test_max_in_day_prefers_the_earliest_day_on_a_tie(migrated_session, me, bulletin, clock):
    clock.now = at(2026, 3, 10, 12, 0)
    for day in (9, 4, 7):
        for hour in (8, 9, 10):
            log(migrated_session, me, at(2026, 3, day, hour, 0))
    log(migrated_session, me, at(2026, 3, 2, 8, 0))
    totals = bulletin()["totals"]
    assert (totals["max_in_day"], totals["max_in_day_date"]) == (3, "2026-03-04")


def test_streak_comes_from_the_season_stats(migrated_session, me, add_stats, bulletin):
    assert bulletin()["streak"] == {"current": 0, "record": 0, "last_gap": None}
    add_stats(me, streak_cur=3, streak_max=16)
    assert bulletin()["streak"] == {"current": 3, "record": 16, "last_gap": None}


def test_hours_weekdays_and_peaks(migrated_session, me, bulletin, clock):
    clock.now = at(2026, 12, 14, 12, 0)
    # Monday 7 Dec x2, Tuesday 8 Dec, Sunday 6 Dec; a July entry checks the Rome offset
    for when in (
        at(2026, 12, 7, 7, 10),
        at(2026, 12, 7, 18, 30),
        at(2026, 12, 8, 8, 0),
        at(2026, 12, 6, 8, 59),
        at(2026, 7, 15, 7, 5),
    ):
        log(migrated_session, me, when)
    body = bulletin()
    expected_hours = [0] * 24
    expected_hours[7], expected_hours[8], expected_hours[18] = 2, 2, 1
    assert body["hours"] == expected_hours
    assert body["weekdays"] == [2, 1, 1, 0, 0, 0, 1]
    assert body["peak_hour"] == 7
    assert body["peak_window"] == {"start_hour": 7, "end_hour": 9, "pct": 80}


@pytest.mark.parametrize(
    ("hours", "peak_hour", "window"),
    [
        ([6, 7, 8], 6, (6, 8, 67)),
        ([6, 7, 8, 8], 8, (7, 9, 75)),
        ([23, 23, 0], 23, (22, 24, 67)),
        ([5] * 8, 5, (4, 6, 100)),
        ([0, 3, 6, 9, 12, 15, 18, 21], 0, (0, 2, 13)),
    ],
)
def test_ties_resolve_to_the_earliest_hour(
    migrated_session, me, bulletin, clock, hours, peak_hour, window
):
    clock.now = at(2026, 12, 14, 23, 0)
    for n, hour in enumerate(hours):
        log(migrated_session, me, at(2026, 11, 1 + n, hour, 0))
    body = bulletin()
    assert body["peak_hour"] == peak_hour
    assert body["peak_window"] == {
        "start_hour": window[0],
        "end_hour": window[1],
        "pct": window[2],
    }


def test_breakdowns_rank_by_count_and_park_unknown_codes_last(
    migrated_session, me, bulletin, clock
):
    clock.now = at(2026, 6, 10, 12, 0)
    specs = [
        {"consistency": "normale", "size": "boss", "shape": "serpente"},
        {"consistency": "normale", "size": "media", "shape": "serpente"},
        {"consistency": "dura", "size": "media", "shape": None},
        {"consistency": "dura", "size": "boss", "shape": "salsiccia"},
        {"consistency": "liquida", "size": "piccola", "shape": None},
        {"consistency": "normale", "size": "media", "shape": None},
        {"consistency": "strano", "size": "gigante", "shape": "mistero"},
        {"consistency": "strano", "size": "media", "shape": None},
    ]
    for n, spec in enumerate(specs):
        log(migrated_session, me, at(2026, 6, 1 + n, 8, 0), **spec)
    body = bulletin()
    assert body["consistency"] == [
        {"code": "normale", "n": 3},
        {"code": "dura", "n": 2},
        {"code": "liquida", "n": 1},
        {"code": None, "n": 2},
    ]
    assert body["size"] == [
        {"code": "media", "n": 4},
        {"code": "boss", "n": 2},
        {"code": "piccola", "n": 1},
        {"code": None, "n": 1},
    ]
    assert body["shape"] == [
        {"code": "serpente", "n": 2},
        {"code": "salsiccia", "n": 1},
        {"code": None, "n": 5},
    ]


def test_only_the_callers_live_entries_of_the_season_count(
    migrated_session, me, other, bulletin, clock
):
    clock.now = at(2027, 3, 10, 12, 0)
    log(migrated_session, me, at(2027, 3, 8, 8, 0), size="boss", weight_g=350)
    log(migrated_session, me, at(2027, 3, 9, 8, 0), deleted=True)
    log(migrated_session, me, at(2026, 6, 1, 8, 0), size="piccola")
    for day in range(1, 10):
        log(
            migrated_session,
            other,
            at(2027, 3, day, 8, 0),
            size="grande",
            lat=45.0,
            lng=9.0,
            country="FR",
        )
    mine = bulletin()
    assert mine["season"] == 2027
    assert mine["totals"]["entries"] == 1
    assert mine["totals"]["weight_g"] == 350
    assert mine["size"] == [{"code": "boss", "n": 1}]
    assert mine["places"]["with_position"] == 0
    assert mine["places"]["countries"] == []
    assert (mine["regularity"]["entries"], mine["regularity"]["days_counted"]) == (1, 2)

    last_year = bulletin("?season=2026")
    assert last_year["totals"]["entries"] == 1
    assert last_year["size"] == [{"code": "piccola", "n": 1}]

    theirs = bulletin(telegram_id=5151)
    assert theirs["totals"]["entries"] == 9
    assert theirs["places"]["countries"] == [{"code": "FR", "n": 9}]


def test_the_response_carries_no_identity_or_coordinates(
    migrated_session, me, other, bulletin, clock
):
    add_city(migrated_session, 3173435, "Milan", "IT", name_it="Milano")
    log(migrated_session, me, at(2026, 12, 14, 8, 0), lat=45.4642, lng=9.19, city_id=3173435)
    log(migrated_session, other, at(2026, 12, 14, 9, 0))
    body = bulletin()
    assert_no_internals(body, telegram_ids=(4242, 5151))
    assert "mario" not in str(body) and "Mario" not in str(body)
    assert "45.46" not in str(body)


@pytest.fixture
def travelled(migrated_session, me, clock):
    clock.now = at(2026, 12, 14, 12, 0)
    add_city(migrated_session, 3173435, "Milan", "IT", name_it="Milano")
    add_city(migrated_session, 3169070, "Rome", "IT", name_it="Roma")
    add_city(migrated_session, 2988507, "Paris", "FR")
    add_city(migrated_session, 2950159, "Berlin", "DE", name_it="Berlino")
    milan = {"lat": 45.46, "lng": 9.19, "city_id": 3173435, "country": "IT"}
    rome = {"lat": 41.9, "lng": 12.49, "city_id": 3169070, "country": "IT"}
    paris = {"lat": 48.85, "lng": 2.35, "city_id": 2988507, "country": "FR"}
    berlin = {"lat": 52.52, "lng": 13.4, "city_id": 2950159, "country": "DE"}
    remote = {"lat": 12.0, "lng": 34.0}
    for when, place in [
        (at(2026, 3, 1, 8, 0), milan),
        (at(2026, 3, 9, 8, 0), milan),
        (at(2026, 8, 20, 8, 0), milan),
        (at(2026, 5, 5, 8, 0), paris),
        (at(2026, 5, 6, 8, 0), paris),
        (at(2026, 6, 7, 8, 0), rome),
        (at(2026, 7, 8, 8, 0), berlin),
        (at(2026, 9, 9, 8, 0), remote),
        (at(2026, 9, 10, 8, 0), {}),
        (at(2026, 9, 11, 8, 0), {}),
    ]:
        log(migrated_session, me, when, **place)
    log(migrated_session, me, at(2026, 9, 12, 8, 0), deleted=True, **paris)
    return migrated_session


def test_places_count_positions_countries_and_cities(travelled, bulletin):
    places = bulletin()["places"]
    assert (places["with_position"], places["without_position"], places["unresolved"]) == (8, 2, 1)
    assert places["countries"] == [
        {"code": "IT", "n": 4},
        {"code": "FR", "n": 2},
        {"code": "DE", "n": 1},
    ]
    assert (places["countries_count"], places["cities_count"]) == (3, 4)
    assert places["cities"] == [
        {
            "geoname_id": 3173435,
            "name": "Milano",
            "country_code": "IT",
            "n": 3,
            "first_date": "2026-03-01",
            "last_date": "2026-08-20",
        },
        {
            "geoname_id": 2988507,
            "name": "Paris",
            "country_code": "FR",
            "n": 2,
            "first_date": "2026-05-05",
            "last_date": "2026-05-06",
        },
        {
            "geoname_id": 2950159,
            "name": "Berlino",
            "country_code": "DE",
            "n": 1,
            "first_date": "2026-07-08",
            "last_date": "2026-07-08",
        },
        {
            "geoname_id": 3169070,
            "name": "Roma",
            "country_code": "IT",
            "n": 1,
            "first_date": "2026-06-07",
            "last_date": "2026-06-07",
        },
    ]
    assert places["next_trophy"] is None


def test_places_list_the_top_ten_cities_but_count_them_all(migrated_session, me, bulletin, clock):
    clock.now = at(2026, 12, 14, 12, 0)
    for n in range(12):
        add_city(migrated_session, 1000 + n, f"Town {n:02d}", "IT")
        for k in range(12 - n):
            log(
                migrated_session,
                me,
                at(2026, 1, 1 + k, 8 + n % 10, 0),
                lat=45.0,
                lng=9.0,
                city_id=1000 + n,
                country="IT",
            )
    places = bulletin()["places"]
    assert places["cities_count"] == 12
    assert [c["n"] for c in places["cities"]] == list(range(12, 2, -1))
    assert places["cities"][0]["name"] == "Town 00"
    assert places["countries"] == [{"code": "IT", "n": sum(range(1, 13))}]


def test_places_fold_suburbs_into_their_metro(migrated_session, me, other, bulletin, clock):
    clock.now = at(2026, 12, 14, 12, 0)
    add_geo_cities(migrated_session)
    for town, when in [
        (CIACULLI, at(2026, 3, 10, 8, 0)),
        (PALERMO, at(2026, 2, 1, 8, 0)),
        (CINISI, at(2026, 6, 15, 8, 0)),
        (MENFI, at(2026, 5, 5, 8, 0)),
        (AGRIGENTO, at(2026, 5, 6, 8, 0)),
        (LISSONE, at(2026, 7, 7, 8, 0)),
        (MILANO, at(2026, 7, 8, 8, 0)),
    ]:
        log(migrated_session, me, when, city_id=town[0], country="IT")
    log(migrated_session, other, at(2026, 9, 9, 8, 0), city_id=CIACULLI[0], country="IT")

    places = bulletin()["places"]

    assert places["cities_count"] == 4
    assert places["cities"] == [
        {
            "geoname_id": PALERMO[0],
            "name": "Palermo",
            "country_code": "IT",
            "n": 3,
            "first_date": "2026-02-01",
            "last_date": "2026-06-15",
        },
        {
            "geoname_id": MILANO[0],
            "name": "Milano",
            "country_code": "IT",
            "n": 2,
            "first_date": "2026-07-07",
            "last_date": "2026-07-08",
        },
        {
            "geoname_id": AGRIGENTO[0],
            "name": "Agrigento",
            "country_code": "IT",
            "n": 1,
            "first_date": "2026-05-06",
            "last_date": "2026-05-06",
        },
        {
            "geoname_id": MENFI[0],
            "name": "Menfi",
            "country_code": "IT",
            "n": 1,
            "first_date": "2026-05-05",
            "last_date": "2026-05-05",
        },
    ]
    assert places["countries"] == [{"code": "IT", "n": 7}]
    assert places["countries_count"] == 1


def test_a_metro_row_that_folds_towns_of_one_visit_day_counts_each_log(
    migrated_session, me, bulletin, clock
):
    clock.now = at(2026, 12, 14, 12, 0)
    add_geo_cities(migrated_session)
    log(migrated_session, me, at(2026, 4, 4, 8, 0), city_id=CIACULLI[0], country="IT")
    log(migrated_session, me, at(2026, 4, 4, 18, 0), city_id=PALERMO[0], country="IT")
    [palermo] = bulletin()["places"]["cities"]
    assert (palermo["name"], palermo["n"]) == ("Palermo", 2)
    assert (palermo["first_date"], palermo["last_date"]) == ("2026-04-04", "2026-04-04")


def countries_config(year: int = 2026):
    cfg = load_season_config(year)
    ladder = [
        a.model_copy(update={"supported": True}) if a.condition.type == "countries" else a
        for a in cfg.achievements
    ]
    return cfg.model_copy(update={"achievements": ladder})


@pytest.fixture
def with_countries(monkeypatch):
    monkeypatch.setattr(svc, "load_season_config", countries_config)


def test_next_trophy_is_the_nearest_locked_country_trophy(travelled, me, with_countries, bulletin):
    assert bulletin()["places"]["next_trophy"] == {
        "code": "geo_world",
        "title": "Cacatore del Mondo",
        "have": 3,
        "target": 3,
        "unlocked": False,
    }

    season = season_by_year(travelled, 2026)
    ensure_season_catalog(travelled, season)
    travelled.add(
        UserAchievement(user_id=me.id, season_id=season.id, code="geo_world", source="engine")
    )
    travelled.flush()
    assert bulletin()["places"]["next_trophy"] == {
        "code": "geo_world_8",
        "title": "Passaporto Pieno",
        "have": 3,
        "target": 8,
        "unlocked": False,
    }

    travelled.add(
        UserAchievement(user_id=me.id, season_id=season.id, code="geo_world_8", source="engine")
    )
    travelled.flush()
    last = bulletin()["places"]["next_trophy"]
    assert (last["code"], last["unlocked"]) == ("geo_world_8", True)


def test_unknown_seasons_are_404(client, auth):
    response = client.get("/bulletin?season=2031", headers=auth())
    assert (response.status_code, response.json()) == (404, {"detail": "season_not_found"})
    assert client.get("/bulletin?season=1999", headers=auth()).status_code == 422


@pytest.fixture
def busy_year(migrated_session, me):
    add_city(migrated_session, 3173435, "Milan", "IT", name_it="Milano")
    season = season_by_year(migrated_session, 2026)
    migrated_session.execute(
        text(
            "INSERT INTO poop_entry (user_id, season_id, occurred_at, consistency, size, shape,"
            " location, xp_awarded, weight_g, lat, lng, city_id, country_code) "
            "SELECT :uid, :sid, timestamptz '2026-01-01 00:00+01' + g * interval '3 hours 30 min',"
            " (ARRAY['normale','dura','morbida','liquida'])[1 + g % 4],"
            " (ARRAY['piccola','media','grande','boss'])[1 + g % 4],"
            " CASE WHEN g % 3 = 0 THEN 'serpente' END, 'casa', 20, 180,"
            " CASE WHEN g % 5 = 0 THEN 45.46 END, CASE WHEN g % 5 = 0 THEN 9.19 END,"
            " CASE WHEN g % 10 = 0 THEN 3173435 END, CASE WHEN g % 10 = 0 THEN 'IT' END "
            "FROM generate_series(1, 2300) g"
        ),
        {"uid": me.id, "sid": season.id},
    )
    migrated_session.flush()
    return migrated_session


def test_a_busy_year_costs_a_handful_of_queries(busy_year, me, clock, sql_log):
    clock.now = at(2026, 12, 14, 12, 0)
    season = season_by_year(busy_year, 2026)
    sql_log.clear()
    out = svc.bulletin(busy_year, me.id, season, clock.now)
    assert len(sql_log) <= 7
    assert out.totals.entries == 2300
    assert out.totals.weight_g == 2300 * 180
    assert sum(out.hours) == sum(out.weekdays) == 2300
    assert (out.places.with_position, out.places.unresolved) == (460, 230)
    assert out.places.cities[0].n == 230


def test_the_archived_worst_case_stays_within_the_budget(
    busy_year, me, clock, sql_log, monkeypatch
):
    monkeypatch.setattr(svc, "load_season_config", countries_config)
    clock.now = JAN_2_2027
    season = season_by_year(busy_year, 2026)
    sql_log.clear()
    out = svc.bulletin(busy_year, me.id, season, clock.now)
    assert len(sql_log) <= 9
    assert out.places.next_trophy is not None
    assert out.days_in_period < 365


def test_a_week_without_any_log_scores_zero_not_the_timing_bonus(
    migrated_session, me, clock, bulletin
):
    clock.now = THURSDAY
    log(migrated_session, me, at(2026, 12, 3, 8, 0))
    regularity = bulletin()["regularity"]
    assert (regularity["entries"], regularity["days_counted"]) == (0, 3)
    assert regularity["timing"] == 0
    assert regularity["score"] == 0
