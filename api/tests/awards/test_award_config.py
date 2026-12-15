import re

import pytest

from app.awards.registry import AWARDS
from app.awards.seasons import DEFAULT_AWARDS, SEASON_AWARDS, awards_for, resolve, variant


def every_set():
    return [*SEASON_AWARDS.values(), *([DEFAULT_AWARDS] if DEFAULT_AWARDS else [])]


def test_registry_is_keyed_by_the_award_code():
    assert all(code == award.code for code, award in AWARDS.items())
    assert all(a.direction in ("desc", "asc") for a in AWARDS.values())


def test_every_award_and_category_carries_a_kebab_case_icon_key():
    key = re.compile(r"[a-z]+(-[a-z]+)*")
    categories = [c for season_set in every_set() for c in season_set.categories]
    icons = [a.icon for a in AWARDS.values()] + [c.icon for c in categories]
    assert all(key.fullmatch(icon) for icon in icons)


@pytest.mark.parametrize("season_set", every_set())
def test_every_listed_award_exists_once_and_sits_in_its_home_category(season_set):
    listed = [resolve(ref) for c in season_set.categories for ref in c.awards]
    assert len({a.code for a in listed}) == len(listed)
    assert all(
        ref in AWARDS for c in season_set.categories for ref in c.awards if isinstance(ref, str)
    )
    for category in season_set.categories:
        assert {resolve(ref).category for ref in category.awards} == {category.code}


def test_the_2026_set_has_five_categories_and_fifteen_awards():
    published = SEASON_AWARDS[2026]
    assert [c.code for c in published.categories] == [
        "volume",
        "costanza",
        "consistenza",
        "taglia",
        "viaggi",
    ]
    assert sum(len(c.awards) for c in published.categories) == 15
    assert published.min_logs_rates == 50


def test_rate_and_ascending_awards_carry_the_floor():
    flagged = {a.code for a in AWARDS.values() if a.rate_floor}
    assert flagged == {
        "trono_tappo",
        "orologio_svizzero",
        "standard_oro",
        "peso_massimo",
        "minimalista",
    }


def test_unlisted_seasons_fall_back_to_the_default():
    assert awards_for(2026) is SEASON_AWARDS[2026]
    assert awards_for(2099) is DEFAULT_AWARDS


def test_a_variant_changes_one_award_without_touching_the_registry():
    renamed = variant("streak", title="Maratona")
    assert (renamed.title, renamed.code, renamed.metric) == (
        "Maratona",
        "streak",
        AWARDS["streak"].metric,
    )
    assert AWARDS["streak"].title == "Streak"
