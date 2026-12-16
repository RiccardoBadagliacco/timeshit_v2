from datetime import timedelta

import pytest

from app.awards import seasons as award_seasons
from app.awards.seasons import variant
from app.models import UserAchievement
from app.services.season_catalog import ensure_season_catalog
from app.services.seasons import season_by_year
from tests.api.bulletin_support import add_city
from tests.api.wall_support import at, entry_of, log, podium_of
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


@pytest.fixture
def people(make_user):
    return {
        name: make_user(7000 + n, first_name=name)
        for n, name in enumerate(("Ann", "Bea", "Cal", "Dan", "Eva", "Fay"), start=1)
    }


def logs(session, user, count, *, first_day=1, hour=8, **fields):
    start = at(2026, 12, first_day, hour)
    for n in range(count):
        log(session, user, start + timedelta(minutes=7 * n), year=2026, **fields)


def test_trono_oro_counts_live_logs_of_the_season_only(wall, migrated_session, people):
    logs(migrated_session, people["Ann"], 3)
    logs(migrated_session, people["Bea"], 2)
    log(migrated_session, people["Bea"], at(2026, 12, 20, 8), deleted=True)
    logs(migrated_session, people["Cal"], 1)
    for n in range(5):
        log(migrated_session, people["Cal"], at(2027, 1, 2 + n, 8), year=2027)
    body = wall()
    assert podium_of(body, "trono_oro") == [(1, ["Ann"]), (2, ["Bea"]), (3, ["Cal"])]
    assert entry_of(body, "trono_oro", "Ann")["value"] == 3.0
    assert entry_of(body, "trono_oro", "Ann")["display"] == "3"
    assert podium_of(wall("?season=2027"), "trono_oro") == [(1, ["Cal"])]


def test_ties_share_the_rank_and_only_three_groups_are_kept(wall, migrated_session, people):
    for name, count in zip(
        ("Ann", "Bea", "Cal", "Dan", "Eva", "Fay"), (5, 5, 4, 3, 2, 1), strict=True
    ):
        logs(migrated_session, people[name], count)
    assert podium_of(wall(), "trono_oro") == [
        (1, ["Ann", "Bea"]),
        (2, ["Cal"]),
        (3, ["Dan"]),
    ]


def test_a_three_way_tie_for_third_keeps_everyone_tied(wall, migrated_session, people):
    for name, count in zip(("Ann", "Bea", "Cal", "Dan", "Eva"), (6, 4, 2, 2, 2), strict=True):
        logs(migrated_session, people[name], count)
    assert podium_of(wall(), "trono_oro") == [
        (1, ["Ann"]),
        (2, ["Bea"]),
        (3, ["Cal", "Dan", "Eva"]),
    ]


def test_kg_totali_shows_an_italian_decimal_comma_rounded_half_up(wall, migrated_session, people):
    logs(migrated_session, people["Ann"], 2, weight_g=54_625)
    logs(migrated_session, people["Bea"], 1, weight_g=4_000)
    body = wall()
    assert podium_of(body, "kg_totali") == [(1, ["Ann"]), (2, ["Bea"])]
    ann = entry_of(body, "kg_totali", "Ann")
    assert (ann["value"], ann["display"]) == (109.25, "109,3 kg")
    assert entry_of(body, "kg_totali", "Bea")["display"] == "4,0 kg"


def test_trono_del_tappo_is_ascending_and_skips_players_under_the_floor(
    wall, migrated_session, people, small_floor
):
    logs(migrated_session, people["Ann"], small_floor, weight_g=200)
    logs(migrated_session, people["Bea"], 10, weight_g=200)
    logs(migrated_session, people["Cal"], small_floor - 1, weight_g=1)
    assert podium_of(wall(), "trono_tappo") == [(1, ["Ann"]), (2, ["Bea"])]


def test_the_published_2026_floor_is_fifty_logs(wall, migrated_session, people):
    assert award_seasons.SEASON_AWARDS[2026].min_logs_rates == 50
    logs(migrated_session, people["Ann"], 49, hour=7)
    logs(migrated_session, people["Bea"], 50, hour=7)
    assert podium_of(wall(), "trono_tappo") == [(1, ["Bea"])]
    assert podium_of(wall(), "trono_oro") == [(1, ["Bea"]), (2, ["Ann"])]


def test_streak_reads_the_season_stats_of_players(wall, migrated_session, people, add_stats):
    logs(migrated_session, people["Ann"], 1)
    logs(migrated_session, people["Bea"], 1)
    add_stats(people["Ann"], streak_max=12)
    add_stats(people["Bea"], streak_max=12)
    add_stats(people["Cal"], streak_max=40)
    add_stats(people["Dan"], year=2027, streak_max=99)
    logs(migrated_session, people["Dan"], 1)
    body = wall()
    assert podium_of(body, "streak") == [(1, ["Ann", "Bea"])]
    assert entry_of(body, "streak", "Ann")["display"] == "12"


def test_orologio_svizzero_is_the_circular_spread_in_local_hours(
    wall, migrated_session, people, small_floor
):
    for day in (1, 2, 3):
        log(migrated_session, people["Ann"], at(2026, 12, day, 8, 0))
    log(migrated_session, people["Bea"], at(2026, 12, 1, 7, 0))
    log(migrated_session, people["Bea"], at(2026, 12, 2, 9, 0))
    log(migrated_session, people["Bea"], at(2026, 12, 3, 8, 0))
    log(migrated_session, people["Cal"], at(2026, 12, 1, 23, 50))
    log(migrated_session, people["Cal"], at(2026, 12, 3, 0, 10))
    log(migrated_session, people["Cal"], at(2026, 12, 5, 0, 0))
    log(migrated_session, people["Dan"], at(2026, 12, 1, 6, 0))
    log(migrated_session, people["Dan"], at(2026, 12, 2, 18, 0))
    log(migrated_session, people["Dan"], at(2026, 12, 3, 12, 0))
    body = wall()
    assert podium_of(body, "orologio_svizzero") == [(1, ["Ann"]), (2, ["Cal"]), (3, ["Bea"])]
    assert entry_of(body, "orologio_svizzero", "Ann")["display"] == "±0,0h"
    assert entry_of(body, "orologio_svizzero", "Cal")["value"] == pytest.approx(0.1361, abs=1e-3)
    assert entry_of(body, "orologio_svizzero", "Bea")["display"] == "±0,8h"


def test_orologio_svizzero_uses_the_local_clock_across_daylight_saving(
    wall, migrated_session, people, small_floor
):
    log(migrated_session, people["Ann"], at(2026, 1, 10, 8, 0))
    log(migrated_session, people["Ann"], at(2026, 7, 10, 8, 0))
    log(migrated_session, people["Ann"], at(2026, 12, 10, 8, 0))
    assert entry_of(wall(), "orologio_svizzero", "Ann")["value"] == 0.0


def test_orologio_svizzero_needs_two_logs_to_have_a_spread(wall, migrated_session, people):
    logs(migrated_session, people["Ann"], 1)
    assert podium_of(wall(), "orologio_svizzero") == []


def test_collezionista_counts_unlocked_achievements_of_the_season(wall, migrated_session, people):
    season = season_by_year(migrated_session, 2026)
    ensure_season_catalog(migrated_session, season)
    for name, codes in {"Ann": ("first", "five", "streak_3"), "Bea": ("first",)}.items():
        logs(migrated_session, people[name], 1)
        for code in codes:
            migrated_session.add(
                UserAchievement(
                    user_id=people[name].id, season_id=season.id, code=code, source="engine"
                )
            )
    migrated_session.flush()
    body = wall()
    assert podium_of(body, "collezionista") == [(1, ["Ann"]), (2, ["Bea"])]
    assert entry_of(body, "collezionista", "Ann")["display"] == "3"


def test_standard_doro_is_the_share_of_normal_logs_with_a_floor(
    wall, migrated_session, people, small_floor
):
    for consistency in ("normale", "normale", "normale", "dura"):
        log(
            migrated_session,
            people["Ann"],
            at(2026, 12, 1 + len(consistency), 8),
            consistency=consistency,
        )
    for n, consistency in enumerate(("normale", "dura", "dura"), start=10):
        log(migrated_session, people["Bea"], at(2026, 12, n, 8), consistency=consistency)
    for n in range(3):
        log(migrated_session, people["Cal"], at(2026, 12, 15 + n, 8), consistency="morbida")
    log(migrated_session, people["Dan"], at(2026, 12, 1, 8), consistency="normale")
    log(migrated_session, people["Dan"], at(2026, 12, 2, 8), consistency="normale")
    body = wall()
    assert podium_of(body, "standard_oro") == [(1, ["Ann"]), (2, ["Bea"])]
    assert entry_of(body, "standard_oro", "Ann")["display"] == "75%"
    assert entry_of(body, "standard_oro", "Ann")["value"] == 75.0
    assert entry_of(body, "standard_oro", "Bea")["display"] == "33%"


def test_percent_display_rounds_half_up(wall, migrated_session, people, small_floor):
    for n in range(8):
        log(
            migrated_session,
            people["Ann"],
            at(2026, 12, 1 + n, 8),
            consistency="normale" if n < 5 else "dura",
        )
    assert entry_of(wall(), "standard_oro", "Ann")["display"] == "63%"


def test_re_delle_palline_counts_pellet_shaped_logs(wall, migrated_session, people):
    logs(migrated_session, people["Ann"], 3, shape="palline", consistency="dura")
    logs(migrated_session, people["Bea"], 2, shape="palline", consistency="dura")
    logs(migrated_session, people["Cal"], 4, shape="pezzetti", consistency="dura")
    logs(migrated_session, people["Dan"], 4, consistency="dura")
    assert podium_of(wall(), "re_palline") == [(1, ["Ann"]), (2, ["Bea"])]


def test_roccia_pura_and_idraulico_count_hard_and_liquid_logs(wall, migrated_session, people):
    logs(migrated_session, people["Ann"], 2, consistency="dura")
    logs(migrated_session, people["Bea"], 1, consistency="dura")
    logs(migrated_session, people["Bea"], 3, consistency="liquida", first_day=10)
    logs(migrated_session, people["Dan"], 4, consistency="dura", shape="palline", first_day=20)
    logs(migrated_session, people["Cal"], 5, consistency="morbida")
    body = wall()
    assert podium_of(body, "roccia_pura") == [(1, ["Ann"]), (2, ["Bea"])]
    assert podium_of(body, "idraulico") == [(1, ["Bea"])]


def test_size_awards(wall, migrated_session, people, small_floor):
    sizes = {
        "Ann": ("boss", "grande", "piccola", "media"),
        "Bea": ("boss", "boss", "boss", "piccola"),
        "Cal": ("piccola", "piccola", "media", "media"),
    }
    for name, row in sizes.items():
        for n, size in enumerate(row):
            log(migrated_session, people[name], at(2026, 12, 1 + n, 8), size=size)
    body = wall()
    assert podium_of(body, "peso_massimo") == [(1, ["Bea"]), (2, ["Ann"])]
    assert entry_of(body, "peso_massimo", "Bea")["display"] == "75%"
    assert entry_of(body, "peso_massimo", "Ann")["display"] == "50%"
    assert podium_of(body, "boss_xl") == [(1, ["Bea"]), (2, ["Ann"])]
    assert podium_of(body, "minimalista") == [(1, ["Cal"]), (2, ["Ann", "Bea"])]
    assert entry_of(body, "minimalista", "Cal")["display"] == "50%"


def test_zero_is_never_a_placement_in_a_most_award(wall, migrated_session, people):
    logs(migrated_session, people["Ann"], 2)
    body = wall()
    for code in ("re_palline", "roccia_pura", "idraulico", "boss_xl", "passaporto", "globetrotter"):
        assert podium_of(body, code) == []


def test_passaporto_counts_distinct_countries_and_lists_their_codes(wall, migrated_session, people):
    log(migrated_session, people["Ann"], at(2026, 12, 1, 8), country="IT")
    log(migrated_session, people["Ann"], at(2026, 12, 2, 8), country="IT")
    log(migrated_session, people["Ann"], at(2026, 12, 3, 8), country="DE")
    log(migrated_session, people["Ann"], at(2026, 12, 4, 8), country="GB")
    log(migrated_session, people["Ann"], at(2026, 12, 5, 8), country=None)
    log(migrated_session, people["Ann"], at(2026, 12, 6, 8), country="FR", deleted=True)
    log(migrated_session, people["Bea"], at(2026, 12, 1, 8), country="IT")
    log(migrated_session, people["Bea"], at(2026, 12, 2, 8), country="IT")
    body = wall()
    assert podium_of(body, "passaporto") == [(1, ["Ann"]), (2, ["Bea"])]
    ann = entry_of(body, "passaporto", "Ann")
    assert (ann["value"], ann["display"], ann["detail"]) == (3.0, "3", ["IT", "DE", "GB"])
    assert entry_of(body, "passaporto", "Bea")["detail"] == ["IT"]


def test_globetrotter_counts_distinct_cities_and_lists_their_names(wall, migrated_session, people):
    add_city(migrated_session, 1, "Milan", "IT", name_it="Milano")
    add_city(migrated_session, 2, "Paris", "FR")
    add_city(migrated_session, 3, "Rome", "IT", name_it="Roma")
    visits = {"Ann": (1, 1, 2, 3), "Bea": (1, 1, 1)}
    for name, cities in visits.items():
        for n, city in enumerate(cities):
            log(migrated_session, people[name], at(2026, 12, 1 + n, 8), city_id=city)
    log(migrated_session, people["Ann"], at(2026, 12, 20, 8))
    body = wall()
    assert podium_of(body, "globetrotter") == [(1, ["Ann"]), (2, ["Bea"])]
    ann = entry_of(body, "globetrotter", "Ann")
    assert (ann["display"], ann["detail"]) == (
        "3",
        ["Milano", "Paris", "Roma"],
    )
    assert entry_of(body, "globetrotter", "Bea")["detail"] == ["Milano"]


def test_globetrotter_counts_real_cities_so_suburbs_fold_into_their_metro(
    wall, migrated_session, people
):
    add_geo_cities(migrated_session)
    where = {
        "palermo": PALERMO[0],
        "ciaculli": CIACULLI[0],
        "cinisi": CINISI[0],
        "menfi": MENFI[0],
        "agrigento": AGRIGENTO[0],
        "milano": MILANO[0],
        "lissone": LISSONE[0],
    }
    visits = {
        "Ann": ("ciaculli", "palermo", "cinisi", "menfi", "milano", "milano", "milano"),
        "Bea": ("lissone", "lissone", "milano", "agrigento"),
        "Cal": ("ciaculli", "cinisi"),
    }
    for name, towns in visits.items():
        for n, town in enumerate(towns):
            log(
                migrated_session,
                people[name],
                at(2026, 12, 1 + n, 8),
                city_id=where[town],
                country="IT",
            )
    body = wall()
    assert podium_of(body, "globetrotter") == [(1, ["Ann"]), (2, ["Bea"]), (3, ["Cal"])]
    ann = entry_of(body, "globetrotter", "Ann")
    assert (ann["value"], ann["display"], ann["detail"]) == (
        3.0,
        "3",
        ["Milano", "Palermo", "Menfi"],
    )
    bea = entry_of(body, "globetrotter", "Bea")
    assert (bea["value"], bea["detail"]) == (2.0, ["Milano", "Agrigento"])
    cleo = entry_of(body, "globetrotter", "Cal")
    assert (cleo["value"], cleo["detail"]) == (1.0, ["Palermo"])
    assert podium_of(body, "passaporto") == [(1, ["Ann", "Bea", "Cal"])]
    assert entry_of(body, "passaporto", "Ann")["detail"] == ["IT"]


def test_mvp_is_the_player_with_most_first_places(wall, migrated_session, people, small_floor):
    logs(migrated_session, people["Ann"], 3, weight_g=100, consistency="dura")
    logs(migrated_session, people["Bea"], 2, weight_g=900, first_day=10)
    body = wall()
    assert set(body["mvp"]) == {"user", "golds", "podiums"}
    assert body["mvp"]["user"]["first_name"] == "Ann"
    assert (body["mvp"]["golds"], body["mvp"]["podiums"]) == (4, 5)
    assert set(body["mvp"]["user"]) == {"handle", "username", "first_name", "photo_url"}


def test_renaming_an_award_for_one_season_leaves_the_others(
    wall, migrated_session, people, monkeypatch
):
    logs(migrated_session, people["Ann"], 2)
    renamed = award_seasons.SeasonAwards(
        categories=(
            award_seasons.CategoryDef(
                "volume", "Volume", "volume", (variant("trono_oro", title="Re dei Log"),)
            ),
        ),
        min_logs_rates=1,
    )
    monkeypatch.setitem(award_seasons.SEASON_AWARDS, 2027, renamed)
    body = wall("?season=2027")
    assert [(a["code"], a["title"]) for c in body["categories"] for a in c["awards"]] == [
        ("trono_oro", "Re dei Log")
    ]
    assert wall("?season=2026")["categories"][0]["awards"][0]["title"] == "Trono d'Oro"
