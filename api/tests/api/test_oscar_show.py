"""The award an Oscar night presents is the Wall's: same ranking code, one award at a time."""

from datetime import timedelta

import pytest

from app.awards import seasons as award_seasons
from app.awards.seasons import awards_for
from app.awards.service import build_wall, rank_award
from app.oscar.show import load_show
from app.services.seasons import season_by_year
from tests.api.wall_support import at, log, podium_of


@pytest.fixture
def people(make_user):
    return {
        name: make_user(
            7000 + n, first_name=name, username=name.lower(), photo_url=f"https://t.me/{name}.jpg"
        )
        for n, name in enumerate(("Ann", "Bea", "Cal", "Dan", "Eva", "Fay"), start=1)
    }


def logs(session, user, count):
    for n in range(count):
        log(session, user, at(2026, 12, 1, 8) + timedelta(minutes=7 * n), year=2026)


def show(session, code="trono_oro", year=2026):
    return load_show(session, year, code)


def test_the_podium_is_the_walls_with_every_tied_entry(migrated_session, people):
    for name, count in zip(("Ann", "Bea", "Cal", "Dan", "Eva"), (5, 5, 4, 3, 2), strict=True):
        logs(migrated_session, people[name], count)
    result = show(migrated_session)
    assert (result.season, result.code, result.title, result.icon, result.subtitle) == (
        2026,
        "trono_oro",
        "Trono d'Oro",
        "crown",
        "log totali",
    )
    assert sorted((n.name, n.rank, n.winner, n.display) for n in result.nominees) == [
        ("Ann", 1, True, "5"),
        ("Bea", 1, True, "5"),
        ("Cal", 2, False, "4"),
        ("Dan", 3, False, "3"),
    ]


def test_it_matches_what_the_wall_says_for_the_same_award(migrated_session, people, monkeypatch):
    for name, count in zip(("Ann", "Bea", "Cal"), (6, 4, 4), strict=True):
        logs(migrated_session, people[name], count)
    season = season_by_year(migrated_session, 2026)
    wall = build_wall(migrated_session, season, awards_for(2026), [2026])
    expected = podium_of(wall.model_dump(), "trono_oro")
    got = {}
    for nominee in show(migrated_session).nominees:
        got.setdefault(nominee.rank, []).append(nominee.name)
    assert [(rank, sorted(names)) for rank, names in sorted(got.items())] == [
        (rank, sorted(names)) for rank, names in expected
    ]


def test_it_computes_only_the_asked_award(migrated_session, people, sql_log):
    logs(migrated_session, people["Ann"], 3)
    sql_log.clear()
    show(migrated_session)
    awards_queries = [s for s, _ in sql_log if "poop_entry" in s]
    full = len(awards_queries)
    sql_log.clear()
    season = season_by_year(migrated_session, 2026)
    build_wall(migrated_session, season, awards_for(2026), [2026])
    assert full < len([s for s, _ in sql_log if "poop_entry" in s]) / 4


def test_nominees_carry_what_the_screens_need(migrated_session, people):
    logs(migrated_session, people["Ann"], 2)
    (only,) = show(migrated_session).nominees
    assert only.user_id == people["Ann"].id
    assert only.name == "Ann"
    assert only.photo_url == "https://t.me/Ann.jpg"


def test_a_user_without_a_first_name_is_shown_by_username(migrated_session, make_user):
    user = make_user(8800, username="ghost", first_name=None)
    logs(migrated_session, user, 2)
    (only,) = show(migrated_session).nominees
    assert only.name == "@ghost" and only.photo_url is None


def test_the_display_is_the_walls_formatted_value(migrated_session, people):
    logs(migrated_session, people["Ann"], 3)
    assert show(migrated_session, "kg_totali").nominees[0].display.endswith("kg")


@pytest.mark.parametrize(
    "year, code",
    [(2031, "trono_oro"), (2026, "no_such_award"), (1999, "trono_oro"), (2026, "")],
)
def test_unknown_season_or_award_is_none(migrated_session, people, year, code):
    logs(migrated_session, people["Ann"], 3)
    assert show(migrated_session, code, year) is None


def test_an_award_nobody_qualifies_for_is_none(migrated_session, people):
    assert show(migrated_session) is None
    logs(migrated_session, people["Ann"], 2)
    assert show(migrated_session, "orologio_svizzero") is None


def test_a_season_without_an_award_set_is_none(migrated_session, people, monkeypatch):
    logs(migrated_session, people["Ann"], 3)
    monkeypatch.setattr(award_seasons, "DEFAULT_AWARDS", None)
    assert show(migrated_session, year=2027) is None


def test_rank_award_finds_awards_in_any_category_and_none_for_others(migrated_session, people):
    logs(migrated_session, people["Ann"], 3)
    season = season_by_year(migrated_session, 2026)
    awards = awards_for(2026)
    assert rank_award(migrated_session, season, awards, "globetrotter").award.code == "globetrotter"
    assert rank_award(migrated_session, season, awards, "nope") is None
