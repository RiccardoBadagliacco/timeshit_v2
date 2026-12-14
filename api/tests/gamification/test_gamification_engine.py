import datetime as dt
import itertools
import json

import pytest
from freezegun import freeze_time

from app.gamification.config import LevelCurve
from app.gamification.engine import (
    EntryFact,
    _chronological,
    compute_stats,
    compute_xp,
    evaluate_achievements,
    level_from_xp,
    local_date_of,
    make_entry,
    progress,
    rank_title,
)
from tests.gamification.helpers import ROME, UTC, entry, rome


def unlocked(cfg, entries, already=()):
    return {u.code: u.unlocked_at for u in evaluate_achievements(cfg, entries, already)}


def daily(cfg, start, days, hour=8, **kw):
    return [
        entry(cfg, rome(start.year, start.month, start.day, hour) + dt.timedelta(days=i), **kw)
        for i in range(days)
    ]


# --- XP / level -----------------------------------------------------------


@pytest.mark.parametrize(
    ("xp", "expected"),
    [
        (-5, (1, 0, 100)),
        (0, (1, 0, 100)),
        (99, (1, 99, 100)),
        (100, (2, 0, 100)),
        (1234, (13, 34, 100)),
    ],
)
def test_level_from_xp_legacy_curve(xp, expected):
    assert level_from_xp(xp) == expected


def test_level_curve_from_config():
    assert level_from_xp(250, LevelCurve(xp_per_level=50)) == (6, 0, 50)


def test_rank_title_follows_the_ladder(cfg26):
    curve = cfg26.level_curve
    assert rank_title(1, curve) == "Novizio del WC"
    assert rank_title(4, curve) == "Novizio del WC"
    assert rank_title(5, curve) == "Apprendista Scarico"
    assert rank_title(99, curve) == "Veterano del Bidet"
    assert rank_title(100, curve) == "Poop Master"
    assert rank_title(152, curve) == "Poop Master"
    assert rank_title(10_000, curve) == cfg26.level_curve.ranks[-1].title


def test_rank_title_needs_a_ladder():
    with pytest.raises(ValueError, match="ranks"):
        rank_title(3, LevelCurve())


def test_compute_xp_samples(cfg26):
    assert compute_xp(cfg26, "normale", "media", "casa") == 55
    assert compute_xp(cfg26, "dura", "boss", "viaggio") == 105
    assert compute_xp(cfg26, None, None, None) == 10
    assert compute_xp(cfg26, "??", "media", "casa", shape="palline") == 35


def test_make_entry_defaults(cfg26):
    e = make_entry(cfg26, rome(2026, 3, 1, 10), "normale", "boss", "casa")
    assert e.weight_g == 350
    assert e.xp_awarded == 85
    assert make_entry(cfg26, rome(2026, 3, 1, 10), xp_awarded=7).xp_awarded == 7
    assert make_entry(cfg26, rome(2026, 3, 1, 10)).weight_g == 180


def test_naive_datetime_rejected(cfg26):
    with pytest.raises(ValueError):
        make_entry(cfg26, dt.datetime(2026, 1, 1, 10))
    with pytest.raises(ValueError):
        local_date_of(dt.datetime(2026, 1, 1), "Europe/Rome")


def test_local_date_capodanno_utc_vs_rome():
    moment = dt.datetime(2025, 12, 31, 23, 30, tzinfo=UTC)
    assert moment.date() == dt.date(2025, 12, 31)
    assert local_date_of(moment, "Europe/Rome") == dt.date(2026, 1, 1)
    assert local_date_of(moment, ROME) == dt.date(2026, 1, 1)


# --- stats ----------------------------------------------------------------


def test_compute_stats(cfg26):
    entries = [
        entry(cfg26, rome(2026, 5, 1, 8), consistency="dura", size="boss", shape="palline"),
        entry(cfg26, rome(2026, 5, 2, 8), location="lavoro"),
        entry(cfg26, rome(2026, 5, 3, 8)),
        entry(cfg26, rome(2026, 5, 3, 20)),
        entry(cfg26, rome(2026, 5, 10, 8), xp_awarded=0),
    ]
    s = compute_stats(cfg26, list(reversed(entries)), today=dt.date(2026, 5, 11))
    assert s.total == 5
    assert s.xp == sum(e.xp_awarded for e in entries)
    assert s.weight_g == 350 + 180 * 4
    assert s.streak_max == 3
    assert s.streak_cur == 1
    assert s.consistency_counts == {"dura": 1, "normale": 4}
    assert s.size_counts == {"boss": 1, "media": 4}
    assert s.shape_counts == {"palline": 1}
    assert s.location_counts == {"casa": 4, "lavoro": 1}
    assert s.last_at == rome(2026, 5, 10, 8)
    assert (s.level, s.xp_in_level) == level_from_xp(s.xp)[:2]


def test_streak_cur_broken_and_empty(cfg26):
    entries = daily(cfg26, dt.date(2026, 5, 1), 4)
    assert compute_stats(cfg26, entries, today=dt.date(2026, 5, 4)).streak_cur == 4
    assert compute_stats(cfg26, entries, today=dt.date(2026, 5, 5)).streak_cur == 4
    assert compute_stats(cfg26, entries, today=dt.date(2026, 5, 6)).streak_cur == 0
    empty = compute_stats(cfg26, [], today=dt.date(2026, 5, 6))
    assert (empty.total, empty.streak_cur, empty.last_at, empty.level) == (0, 0, None, 1)


@freeze_time("2026-05-05T22:30:00Z")
def test_streak_cur_uses_rome_today(cfg26):
    entries = daily(cfg26, dt.date(2026, 5, 4), 2, hour=9)
    assert compute_stats(cfg26, entries).streak_cur == 2
    entries = daily(cfg26, dt.date(2026, 5, 3), 2, hour=9)
    assert compute_stats(cfg26, entries).streak_cur == 0


def test_streak_across_dst_changes(cfg26):
    spring = [
        entry(cfg26, dt.datetime(2026, 3, 27, 23, 30, tzinfo=UTC)),
        entry(cfg26, dt.datetime(2026, 3, 28, 23, 30, tzinfo=UTC)),
        entry(cfg26, dt.datetime(2026, 3, 29, 22, 30, tzinfo=UTC)),
    ]
    assert [e.local_date.day for e in spring] == [28, 29, 30]
    assert compute_stats(cfg26, spring, today=dt.date(2026, 3, 30)).streak_max == 3
    autumn = [
        entry(cfg26, dt.datetime(2026, 10, 24, 22, 30, tzinfo=UTC)),
        entry(cfg26, dt.datetime(2026, 10, 25, 23, 30, tzinfo=UTC)),
        entry(cfg26, dt.datetime(2026, 10, 26, 23, 30, tzinfo=UTC)),
    ]
    assert [e.local_date.day for e in autumn] == [25, 26, 27]
    s = compute_stats(cfg26, autumn, today=dt.date(2026, 10, 27))
    assert (s.streak_max, s.streak_cur) == (3, 3)


# --- achievements: one test per condition type ----------------------------


def test_total_poops(cfg26):
    entries = daily(cfg26, dt.date(2026, 2, 1), 5, hour=10)
    got = unlocked(cfg26, entries)
    assert got["first"] == entries[0].occurred_at
    assert got["five"] == entries[4].occurred_at
    assert "ten" not in got


def test_consistency_count_type_soft_now_matches(cfg26):
    entries = [entry(cfg26, rome(2026, 2, 1, 10) + dt.timedelta(hours=i)) for i in range(10)]
    entries += [
        entry(cfg26, rome(2026, 3, 1, 10) + dt.timedelta(hours=i), consistency="dura")
        for i in range(15)
    ]
    got = unlocked(cfg26, entries)
    assert got["soft_cloud"] == entries[9].occurred_at
    assert got["hard_rock"] == entries[-1].occurred_at
    assert "norm_20" not in got


def test_shape_count_pellets(cfg26):
    entries = [
        entry(
            cfg26, rome(2026, 2, 1, 0) + dt.timedelta(hours=i), consistency="dura", shape="palline"
        )
        for i in range(10)
    ]
    got = unlocked(cfg26, entries)
    assert got["pellet_pro"] == entries[9].occurred_at
    assert "pellet_marathon" not in got
    assert "hard_rock" not in got


def test_size_count(cfg26):
    entries = [
        entry(cfg26, rome(2026, 2, 1, 0) + dt.timedelta(hours=i), size="boss") for i in range(3)
    ]
    entries += [
        entry(cfg26, rome(2026, 2, 3, 0) + dt.timedelta(hours=i), size="grande") for i in range(5)
    ]
    got = unlocked(cfg26, entries)
    assert got["xl_god"] == entries[2].occurred_at
    assert got["heavy_master"] == entries[-1].occurred_at


def test_location_count(cfg26):
    entries = [
        entry(cfg26, rome(2026, 2, 1, 0) + dt.timedelta(hours=i), location="natura")
        for i in range(5)
    ]
    assert unlocked(cfg26, entries)["wild_5"] == entries[4].occurred_at


@pytest.mark.parametrize(
    ("local_time", "code", "expected"),
    [
        ((0, 0), "night_owl", True),
        ((3, 15), "night_owl", True),
        ((5, 0), "night_owl", True),
        ((5, 1), "night_owl", False),
        ((23, 59), "night_owl", False),
        ((9, 0), "morning_boost", True),
        ((9, 0, 1), "morning_boost", False),
        ((12, 0), "lunch_break", True),
        ((14, 30), "lunch_break", False),
    ],
)
def test_time_range(cfg26, local_time, code, expected):
    e = entry(cfg26, rome(2026, 6, 10, *local_time))
    assert (code in unlocked(cfg26, [e])) is expected


def test_time_range_uses_rome_not_utc(cfg26):
    e = entry(cfg26, dt.datetime(2026, 7, 1, 22, 30, tzinfo=UTC))
    got = unlocked(cfg26, [e])
    assert "night_owl" in got


def test_time_range_wrapping_midnight(cfg26):
    raw = cfg26.model_dump(mode="json")
    raw["achievements"] = [
        {
            "code": "late",
            "title": "t",
            "emoji": "e",
            "condition": {"type": "time_range", "start": "23:00", "end": "02:00"},
        }
    ]
    cfg = type(cfg26).model_validate(raw)
    hits = {
        h: "late" in unlocked(cfg, [entry(cfg, rome(2026, 6, 10, h, 30))])
        for h in (22, 23, 0, 1, 2, 3)
    }
    assert hits == {22: False, 23: True, 0: True, 1: True, 2: False, 3: False}


def test_date_fixed_holiday(cfg26):
    e1 = entry(cfg26, rome(2026, 12, 25, 15))
    e2 = entry(cfg26, rome(2026, 12, 24, 23, 59))
    got = unlocked(cfg26, [e1, e2])
    assert got["holiday_natale"] == e1.occurred_at
    assert "holiday_santo_stefano" not in got


def test_capodanno_utc_vs_rome(cfg26, cfg27):
    late_utc = entry(cfg26, dt.datetime(2025, 12, 31, 23, 30, tzinfo=UTC))
    assert unlocked(cfg26, [late_utc])["holiday_capodanno"] == late_utc.occurred_at
    nye = entry(cfg27, dt.datetime(2026, 12, 31, 22, 59, tzinfo=UTC))
    assert "holiday_capodanno" not in unlocked(cfg27, [nye])
    ny = entry(cfg27, dt.datetime(2026, 12, 31, 23, 0, tzinfo=UTC))
    assert "holiday_capodanno" in unlocked(cfg27, [ny])


def test_2027_easter(cfg27):
    got = unlocked(cfg27, [entry(cfg27, rome(2027, 3, 28, 10))])
    assert "holiday_pasqua" in got


def test_daily_streak(cfg26):
    entries = daily(cfg26, dt.date(2026, 3, 1), 2) + daily(cfg26, dt.date(2026, 3, 4), 7)
    got = unlocked(cfg26, entries)
    assert got["streak_3"] == entries[4].occurred_at
    assert got["streak_7"] == entries[-1].occurred_at
    assert "streak_30" not in got


def test_daily_streak_across_dst(cfg26):
    entries = [entry(cfg26, rome(2026, 3, d, 0, 30)) for d in range(26, 32)]
    entries.append(entry(cfg26, rome(2026, 4, 1, 0, 30)))
    assert len(entries) == 7
    assert unlocked(cfg26, entries)["streak_7"] == entries[-1].occurred_at


def test_unique_locations(cfg26):
    coords = [
        (45.4642, 9.19),
        (45.4643, 9.1901),
        (45.47, 9.19),
        (41.9, 12.5),
        (43.77, 11.25),
        (44.49, 11.34),
        (40.85, 14.27),
    ]
    entries = [
        entry(
            cfg26, rome(2026, 4, 1, 8) + dt.timedelta(hours=i), location="viaggio", lat=lat, lng=lng
        )
        for i, (lat, lng) in enumerate(coords)
    ]
    entries.insert(1, entry(cfg26, rome(2026, 4, 1, 8, 30)))
    got = unlocked(cfg26, entries)
    assert got["geo_new_5"] == entries[6].occurred_at
    assert progress(cfg26, entries)["geo_new_20"] == (6, 20)


def test_unique_locations_ignores_home(cfg26):
    coords = [(45.0 + i * 0.01, 9.0) for i in range(8)]
    home = [
        entry(cfg26, rome(2026, 4, 1, 8) + dt.timedelta(hours=i), location="casa", lat=lat, lng=lng)
        for i, (lat, lng) in enumerate(coords)
    ]
    assert "geo_new_5" not in unlocked(cfg26, home)
    assert progress(cfg26, home)["geo_new_5"] == (0, 5)
    away = [
        entry(
            cfg26, rome(2026, 4, 2, 8) + dt.timedelta(hours=i), location="viaggio", lat=lat, lng=lng
        )
        for i, (lat, lng) in enumerate(coords[:5])
    ]
    assert "geo_new_5" in unlocked(cfg26, home + away)
    assert progress(cfg26, home + away)["geo_new_5"] == (5, 5)


def test_poops_in_one_day(cfg26):
    entries = [entry(cfg26, rome(2026, 4, 1, 22)), entry(cfg26, rome(2026, 4, 1, 23))]
    entries.append(entry(cfg26, dt.datetime(2026, 4, 1, 22, 30, tzinfo=UTC)))
    entries.append(entry(cfg26, rome(2026, 4, 2, 10)))
    assert "combo_day_3" not in unlocked(cfg26, entries)
    assert entries[2].local_date == dt.date(2026, 4, 2)
    entries.append(entry(cfg26, rome(2026, 4, 2, 11)))
    assert unlocked(cfg26, entries)["combo_day_3"] == rome(2026, 4, 2, 11)


def test_weekend_poops(cfg26):
    sat = dt.date(2026, 4, 4)
    assert sat.weekday() == 5
    entries = daily(cfg26, sat, 7)
    entries += [entry(cfg26, rome(2026, 4, 11, 9) + dt.timedelta(hours=i)) for i in range(8)]
    got = unlocked(cfg26, entries)
    assert got["weekend_lover"] == rome(2026, 4, 11, 16)
    assert progress(cfg26, entries)["weekend_legend"] == (10, 25)


def test_weekend_by_rome_date(cfg26):
    e = entry(cfg26, dt.datetime(2026, 4, 3, 22, 30, tzinfo=UTC))
    assert e.local_date.weekday() == 5
    assert progress(cfg26, [e])["weekend_lover"] == (1, 10)


def test_days_without_poop(cfg26):
    entries = [
        entry(cfg26, rome(2026, 5, 1, 23)),
        entry(cfg26, rome(2026, 5, 4, 0, 30)),
        entry(cfg26, rome(2026, 5, 8, 9)),
    ]
    got = unlocked(cfg26, entries)
    assert "zero_day_3" not in unlocked(cfg26, entries[:2])
    assert got["zero_day_3"] == entries[2].occurred_at
    assert "zero_day_7" not in got
    assert progress(cfg26, entries)["zero_day_7"] == (3, 7)


def test_max_minutes_between_two_poops(cfg26):
    base = rome(2026, 5, 1, 23, 50)
    entries = [entry(cfg26, base), entry(cfg26, base + dt.timedelta(minutes=30))]
    got = unlocked(cfg26, entries)
    assert got["speedrun_double"] == entries[1].occurred_at
    assert "speedrun_lightning" not in got
    entries.append(entry(cfg26, base + dt.timedelta(minutes=40)))
    assert unlocked(cfg26, entries)["speedrun_lightning"] == entries[2].occurred_at
    far = [entry(cfg26, base), entry(cfg26, base + dt.timedelta(minutes=31))]
    assert "speedrun_double" not in unlocked(cfg26, far)


def test_unique_consistency_in_day(cfg26):
    entries = [
        entry(cfg26, rome(2026, 5, 1, 23), consistency="dura"),
        entry(cfg26, rome(2026, 5, 2, 0, 10), consistency="liquida"),
        entry(cfg26, rome(2026, 5, 2, 1), consistency="morbida"),
    ]
    assert "combo_types" not in unlocked(cfg26, entries)
    entries.append(entry(cfg26, rome(2026, 5, 2, 9), consistency="liquida"))
    entries.append(entry(cfg26, rome(2026, 5, 2, 10), consistency="normale"))
    assert unlocked(cfg26, entries)["combo_types"] == rome(2026, 5, 2, 10)


def test_unsupported_never_unlock(cfg26):
    entries = [
        entry(
            cfg26,
            rome(2026, 6, 1, 8) + dt.timedelta(days=i),
            location="viaggio",
            lat=10.0 * i,
            lng=10.0 * i,
        )
        for i in range(10)
    ]
    got = unlocked(cfg26, entries)
    assert not {"geo_world", "geo_world_8", "geo_far_20km", "geo_far_100km"} & set(got)
    p = progress(cfg26, entries)
    assert p["geo_world"] == (0, 3)
    assert p["geo_far_100km"] == (0, 100)


# --- replay semantics -----------------------------------------------------


def test_replay_is_order_independent_and_deterministic(cfg26):
    entries = daily(cfg26, dt.date(2026, 3, 1), 12)
    a = evaluate_achievements(cfg26, entries)
    b = evaluate_achievements(cfg26, list(reversed(entries)))
    assert a == b
    assert [u.unlocked_at for u in a] == sorted(u.unlocked_at for u in a)


def test_already_unlocked_skipped(cfg26):
    entries = daily(cfg26, dt.date(2026, 3, 1), 5)
    got = unlocked(cfg26, entries, already={"first", "streak_3"})
    assert "first" not in got and "streak_3" not in got
    assert "five" in got


def test_deleted_entries_excluded_by_caller(cfg26):
    entries = daily(cfg26, dt.date(2026, 3, 1), 3)
    kept = [entries[0], entries[2]]
    got = unlocked(cfg26, kept)
    assert "streak_3" not in got
    assert compute_stats(cfg26, kept, today=dt.date(2026, 3, 3)).total == 2


def test_progress_basic(cfg26):
    entries = daily(cfg26, dt.date(2026, 3, 1), 4, consistency="dura", shape="palline")
    p = progress(cfg26, entries)
    assert p["first"] == (1, 1)
    assert p["ten"] == (4, 10)
    assert p["pellet_pro"] == (4, 10)
    assert p["streak_3"] == (3, 3)
    assert p["streak_7"] == (4, 7)
    assert p["morning_boost"] == (1, 1)
    assert p["night_owl"] == (0, 1)
    assert p["holiday_natale"] == (0, 1)
    assert set(p) == {a.code for a in cfg26.achievements}


def test_entry_fact_is_plain_dataclass():
    e = EntryFact(
        occurred_at=dt.datetime(2026, 1, 1, tzinfo=UTC),
        local_date=dt.date(2026, 1, 1),
        consistency=None,
        size=None,
        shape=None,
        location=None,
        lat=None,
        lng=None,
        xp_awarded=0,
        weight_g=180,
    )
    assert e.weight_g == 180


def test_same_timestamp_ordered_by_id(cfg26):
    when = rome(2026, 4, 1, 9)
    facts = [
        entry(cfg26, rome(2026, 4, 1, 8), id=1),
        entry(cfg26, when, location="lavoro", id=7),
        entry(cfg26, when, location="casa", id=3),
    ]
    assert [e.id for e in _chronological(reversed(facts))] == [1, 3, 7]
    results = {
        (
            tuple(sorted(unlocked(cfg26, list(perm)).items())),
            tuple(sorted(progress(cfg26, list(perm)).items())),
            json.dumps(compute_stats(cfg26, list(perm), today=dt.date(2026, 4, 1)).to_counts()),
        )
        for perm in itertools.permutations(facts)
    }
    assert len(results) == 1


def test_same_timestamp_without_id_keeps_input_order(cfg26):
    when = rome(2026, 4, 1, 9)
    first, second = entry(cfg26, when), entry(cfg26, when, location="lavoro")
    assert _chronological([first, second]) == [first, second]
    assert _chronological([second, first]) == [second, first]


def test_to_counts_shape_and_json(cfg26):
    empty = compute_stats(cfg26, [], today=dt.date(2026, 5, 6)).to_counts()
    assert empty == {"consistency": {}, "size": {}, "shape": {}, "location": {}}
    entries = [
        entry(cfg26, rome(2026, 5, 1, 8), consistency="dura", size="boss", shape="palline"),
        entry(cfg26, rome(2026, 5, 2, 8), location="lavoro"),
    ]
    stats = compute_stats(cfg26, entries, today=dt.date(2026, 5, 2))
    counts = stats.to_counts()
    assert list(counts) == ["consistency", "size", "shape", "location"]
    assert counts == {
        "consistency": {"dura": 1, "normale": 1},
        "size": {"boss": 1, "media": 1},
        "shape": {"palline": 1},
        "location": {"casa": 1, "lavoro": 1},
    }
    assert json.loads(json.dumps(counts)) == counts
    counts["size"]["boss"] = 99
    assert stats.size_counts["boss"] == 1
