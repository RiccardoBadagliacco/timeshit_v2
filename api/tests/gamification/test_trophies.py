import datetime as dt
import typing

import pytest

from app.gamification.config import UNSUPPORTED_CONDITION_TYPES, Condition
from app.gamification.trophies import (
    BINARY_CONDITION_TYPES,
    CATEGORY_BY_CONDITION,
    Progress,
    category_of,
    is_measurable,
    pick_targets,
    progress_label,
    trophy_progress,
)
from tests.gamification.helpers import entry, rome


def _condition_types() -> set[str]:
    union = typing.get_args(Condition)[0]
    return {typing.get_args(m.model_fields["type"].annotation)[0] for m in typing.get_args(union)}


def days(cfg, count, start=dt.date(2026, 3, 1), **kw):
    return [
        entry(cfg, rome(start.year, start.month, start.day, 8) + dt.timedelta(days=i), **kw)
        for i in range(count)
    ]


def test_every_condition_type_has_a_category():
    assert set(CATEGORY_BY_CONDITION) == _condition_types()


def test_condition_types_are_measurable_binary_or_unsupported_never_two():
    types = _condition_types()
    assert BINARY_CONDITION_TYPES.isdisjoint(UNSUPPORTED_CONDITION_TYPES)
    assert (BINARY_CONDITION_TYPES | UNSUPPORTED_CONDITION_TYPES) < types
    assert BINARY_CONDITION_TYPES == {"time_range", "date", "max_minutes_between_two_poops"}


@pytest.mark.parametrize(
    ("code", "category", "measurable"),
    [
        ("first", "totals", True),
        ("pellet_pro", "consistency", True),
        ("hard_rock", "consistency", True),
        ("heavy_master", "size", True),
        ("office_10", "location", True),
        ("geo_new_5", "geo", True),
        ("geo_far_20km", "geo", False),
        ("geo_world", "geo", False),
        ("night_owl", "time", False),
        ("weekend_lover", "time", True),
        ("streak_7", "streak", True),
        ("zero_day_3", "streak", True),
        ("combo_day_3", "combo", True),
        ("combo_types", "combo", True),
        ("speedrun_double", "combo", False),
        ("holiday_natale", "special", False),
    ],
)
def test_category_and_measurability_by_code(cfg26, code, category, measurable):
    ach = cfg26.achievement(code)
    assert category_of(ach) == category
    assert is_measurable(ach) is measurable


def test_every_configured_achievement_is_classified(cfg26, cfg27):
    for cfg in (cfg26, cfg27):
        for ach in cfg.achievements:
            assert category_of(ach) != "secret"
            assert isinstance(is_measurable(ach), bool)


def test_progress_only_covers_measurable_achievements(cfg26):
    prog = trophy_progress(cfg26, [], set())
    assert prog["five"] == Progress(0, 5, "Log totali")
    for code in ("night_owl", "holiday_natale", "speedrun_double", "geo_world", "geo_far_20km"):
        assert code not in prog
    assert set(prog) == {a.code for a in cfg26.achievements if is_measurable(a)}


def test_progress_counts_the_callers_entries(cfg26):
    prog = trophy_progress(cfg26, days(cfg26, 3, size="boss"), set())
    assert (prog["five"].current, prog["five"].target) == (3, 5)
    assert (prog["xl_god"].current, prog["xl_god"].target) == (3, 3)
    assert (prog["xl_10"].current, prog["xl_10"].target) == (3, 10)
    assert (prog["streak_7"].current, prog["streak_7"].target) == (3, 7)


def test_progress_never_exceeds_the_target(cfg26):
    prog = trophy_progress(cfg26, days(cfg26, 12), {"five"})
    assert all(p.current <= p.target for p in prog.values())
    assert (prog["ten"].current, prog["ten"].target) == (10, 10)


def test_an_unlocked_achievement_reads_as_complete_even_if_entries_fall_short(cfg26):
    prog = trophy_progress(cfg26, [], {"hundred_100"})
    assert (prog["hundred_100"].current, prog["hundred_100"].target) == (100, 100)
    assert prog["five"].current == 0


def test_unlocked_codes_not_in_the_season_are_ignored(cfg26):
    assert "ghost" not in trophy_progress(cfg26, [], {"ghost"})


@pytest.mark.parametrize(
    ("code", "label"),
    [
        ("first", "Log totali"),
        ("xl_god", "Boss"),
        ("pellet_pro", "Palline"),
        ("soft_cloud", "Normale"),
        ("office_10", "Lavoro"),
        ("streak_3", "Streak di giorni"),
        ("geo_new_5", "Luoghi diversi"),
        ("combo_day_3", "Log in un giorno"),
        ("weekend_lover", "Log nel weekend"),
        ("zero_day_3", "Giorni di stop"),
        ("combo_types", "Consistenze diverse in un giorno"),
    ],
)
def test_progress_label(cfg26, code, label):
    assert progress_label(cfg26, cfg26.achievement(code)) == label


def test_pick_targets_orders_by_ratio_then_remaining_then_sort(cfg26):
    prog = {
        "five": Progress(4, 5, "x"),
        "legend_50": Progress(40, 50, "x"),
        "ten": Progress(4, 10, "x"),
        "twenty_five": Progress(5, 25, "x"),
        "first": Progress(0, 1, "x"),
    }
    picked = pick_targets(cfg26, prog, {"first"})
    assert [a.code for a in picked] == ["five", "legend_50", "ten"]
    assert [a.code for a in pick_targets(cfg26, prog, {"first"}, limit=1)] == ["five"]


def test_pick_targets_skips_hidden_unlocked_and_unmeasurable(cfg26):
    prog = trophy_progress(cfg26, days(cfg26, 4), set())
    prog["holiday_natale"] = Progress(1, 2, "x")
    codes = {a.code for a in pick_targets(cfg26, prog, {"first"}, limit=100)}
    assert "holiday_natale" not in codes
    assert "first" not in codes
    assert "night_owl" not in codes
    assert "geo_world" not in codes
    assert "five" in codes


def test_pick_targets_skips_locked_but_already_reached(cfg26):
    prog = {"five": Progress(5, 5, "x"), "ten": Progress(1, 10, "x")}
    assert [a.code for a in pick_targets(cfg26, prog, set())] == ["ten"]


def test_new_player_gets_the_easiest_goals_first(cfg26):
    picked = pick_targets(cfg26, trophy_progress(cfg26, [], set()), set())
    assert len(picked) == 3
    assert picked[0].code == "first"
