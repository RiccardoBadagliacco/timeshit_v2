import dataclasses
import datetime as dt

from app.gamification.engine import (
    EntryFact,
    compute_stats,
    evaluate_achievements,
    progress,
)
from app.gamification.trophies import Progress, is_measurable, trophy_progress
from tests.gamification.helpers import entry, rome

COUNTRY_CODES = ["IT", "FR", "ES", "DE", "AT", "CH", "GB", "PT"]


def trip(cfg, countries, year=2027, extra=()):
    start = dt.datetime(year, 6, 1, 9, tzinfo=dt.UTC)
    return [
        entry(cfg, start + dt.timedelta(days=i), country_code=c)
        for i, c in enumerate([*countries, *extra])
    ]


def without_countries(entries):
    return [dataclasses.replace(e, country_code=None) for e in entries]


def test_countries_trophies_unlock_in_2027_at_the_entry_that_reaches_the_target(cfg27):
    entries = trip(cfg27, ["IT", "IT", "FR", "ES", "FR"])
    got = {u.code: u.unlocked_at for u in evaluate_achievements(cfg27, entries)}
    assert got["geo_world"] == entries[3].occurred_at
    assert "geo_world_8" not in got


def test_countries_count_distinct_codes_and_ignore_unresolved_entries(cfg27):
    entries = trip(cfg27, ["IT", "IT", "IT", None, None, "FR"])
    assert "geo_world" not in {u.code for u in evaluate_achievements(cfg27, entries)}
    assert progress(cfg27, entries)["geo_world"] == (2, 3)


def test_the_eighth_country_unlocks_the_passport(cfg27):
    entries = trip(cfg27, COUNTRY_CODES)
    got = {u.code: u.unlocked_at for u in evaluate_achievements(cfg27, entries)}
    assert got["geo_world"] == entries[2].occurred_at
    assert got["geo_world_8"] == entries[7].occurred_at


def test_already_unlocked_countries_trophy_is_not_issued_twice(cfg27):
    entries = trip(cfg27, COUNTRY_CODES)
    got = {u.code for u in evaluate_achievements(cfg27, entries, already_unlocked={"geo_world"})}
    assert "geo_world" not in got and "geo_world_8" in got


def test_home_entries_still_count_their_country(cfg27):
    start = dt.datetime(2027, 6, 1, 9, tzinfo=dt.UTC)
    entries = [
        entry(cfg27, start + dt.timedelta(days=i), location="casa", country_code=c)
        for i, c in enumerate(["IT", "FR", "ES"])
    ]
    assert "geo_world" in {u.code for u in evaluate_achievements(cfg27, entries)}


def test_countries_progress_is_measurable_in_2027_only(cfg26, cfg27):
    assert is_measurable(cfg27.achievement("geo_world"))
    assert not is_measurable(cfg26.achievement("geo_world"))
    prog = trophy_progress(cfg27, trip(cfg27, ["IT", "FR"]), set())
    assert prog["geo_world"] == Progress(2, 3, "Paesi diversi")
    assert prog["geo_world_8"] == Progress(2, 8, "Paesi diversi")
    assert "geo_world" not in trophy_progress(cfg26, trip(cfg26, ["IT"], year=2026), set())


def test_2026_evaluation_is_identical_with_or_without_places_resolved(cfg26):
    entries = trip(cfg26, COUNTRY_CODES + ["IT"] * 20, year=2026)
    bare = without_countries(entries)
    today = dt.date(2026, 12, 14)

    assert evaluate_achievements(cfg26, entries) == evaluate_achievements(cfg26, bare)
    assert progress(cfg26, entries) == progress(cfg26, bare)
    assert trophy_progress(cfg26, entries, set()) == trophy_progress(cfg26, bare, set())
    assert compute_stats(cfg26, entries, today=today) == compute_stats(cfg26, bare, today=today)
    codes = {u.code for u in evaluate_achievements(cfg26, entries)}
    assert not codes & {"geo_world", "geo_world_8"}
    assert progress(cfg26, entries)["geo_world"] == (0, 3)


def test_entry_fact_country_code_is_optional(cfg26):
    e = entry(cfg26, rome(2026, 3, 1, 9))
    assert isinstance(e, EntryFact) and e.country_code is None
