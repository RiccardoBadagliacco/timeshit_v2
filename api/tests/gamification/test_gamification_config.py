import json
import os
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.gamification.config import (
    SEASON_GATED_CONDITION_TYPES,
    SEASONS_DIR,
    UNSUPPORTED_CONDITION_TYPES,
    AchievementDef,
    LevelCurve,
    SeasonConfig,
    SeasonConfigNotFound,
    available_seasons,
    load_season_config,
)

LEGACY_RELPATH = Path("timeshit_be/app/gamification/game_config.json")


def _find_legacy_config() -> Path | None:
    override = os.environ.get("LEGACY_GAME_CONFIG")
    if override:
        path = Path(override)
        return path if path.is_file() else None
    for parent in Path(__file__).resolve().parents:
        candidate = parent / LEGACY_RELPATH
        if candidate.is_file():
            return candidate
    return None


LEGACY_CONFIG = _find_legacy_config()

SUPPORTED_TYPES = {
    "total_poops",
    "consistency_count",
    "size_count",
    "location_count",
    "shape_count",
    "time_range",
    "date",
    "daily_streak",
    "unique_locations",
    "poops_in_one_day",
    "weekend_poops",
    "days_without_poop",
    "max_minutes_between_two_poops",
    "unique_consistency_in_day",
}


@pytest.mark.parametrize("year", [2026, 2027])
def test_season_configs_validate(year):
    cfg = load_season_config(year)
    assert cfg.year == year
    assert cfg.timezone == "Europe/Rome"
    assert cfg.water_goal_ml == 2000
    assert {k: v.weight_g for k, v in cfg.size.items()} == {
        "piccola": 120,
        "media": 180,
        "grande": 250,
        "boss": 350,
    }
    assert set(cfg.consistency) == {"dura", "normale", "morbida", "liquida"}
    assert set(cfg.shape) == {"serpente", "salsiccia", "tronchetto", "pezzetti", "palline"}
    assert set(cfg.location) == {"casa", "lavoro", "natura", "pubblico", "viaggio", "ospite"}
    assert len(cfg.achievements) == 68
    assert cfg.bucket.target_kg == 1000


def test_available_seasons():
    assert {2026, 2027} <= set(available_seasons())


def test_missing_season():
    with pytest.raises(SeasonConfigNotFound):
        load_season_config(1999)


@pytest.mark.parametrize("year", [2026, 2027])
def test_every_condition_supported_or_flagged(year):
    cfg = load_season_config(year)
    countries_on = year == 2027
    for a in cfg.achievements:
        t = a.condition.type
        if t in UNSUPPORTED_CONDITION_TYPES:
            assert a.supported is False, a.code
        elif t in SEASON_GATED_CONDITION_TYPES:
            assert a.supported is countries_on, a.code
        else:
            assert t in SUPPORTED_TYPES, a.code
            assert a.supported is True, a.code
    unsupported = {a.code for a in cfg.achievements if not a.supported}
    assert unsupported == {"geo_far_20km", "geo_far_100km", "geo_far_250km"} | (
        set() if countries_on else {"geo_world", "geo_world_8"}
    )


def test_all_condition_types_present_in_2026(cfg26):
    types = {a.condition.type for a in cfg26.achievements}
    assert types == SUPPORTED_TYPES | UNSUPPORTED_CONDITION_TYPES | SEASON_GATED_CONDITION_TYPES


def test_2027_only_dates_differ(cfg26, cfg27):
    a26 = {a.code: a for a in cfg26.achievements}
    for a in cfg27.achievements:
        old = a26[a.code]
        if a.condition.type == "date":
            assert a.condition.date.year == 2027
            assert a.condition.holiday == old.condition.holiday
            if a.condition.holiday not in {"pasqua", "pasquetta"}:
                assert (a.condition.date.month, a.condition.date.day) == (
                    old.condition.date.month,
                    old.condition.date.day,
                )
        elif a.condition.type in SEASON_GATED_CONDITION_TYPES:
            assert a.model_dump() == old.model_dump() | {"supported": True}
        else:
            assert a.model_dump() == old.model_dump()
    assert cfg27.achievement("holiday_pasqua").condition.date.isoformat() == "2027-03-28"
    assert cfg27.achievement("holiday_pasquetta").condition.date.isoformat() == "2027-03-29"


def test_legacy_pellets_xp_documented(cfg26):
    assert cfg26.legacy is not None
    assert cfg26.legacy.pellets_consistency_xp == 12
    assert "palline" in cfg26.legacy.pellets_note


@pytest.mark.skipif(
    LEGACY_CONFIG is None,
    reason="legacy game_config.json not found: set LEGACY_GAME_CONFIG or place timeshit_be "
    "in an ancestor directory",
)
def test_2026_faithful_to_legacy(cfg26):
    legacy = json.loads(LEGACY_CONFIG.read_text(encoding="utf-8"))
    assert cfg26.base_xp == legacy["base_xp"]
    pairs = {
        ("consistency", "hard"): "dura",
        ("consistency", "normal"): "normale",
        ("consistency", "morbida"): "morbida",
        ("consistency", "liq"): "liquida",
        ("size", "S"): "piccola",
        ("size", "M"): "media",
        ("size", "L"): "grande",
        ("size", "XL"): "boss",
        ("location", "home"): "casa",
        ("location", "work"): "lavoro",
        ("location", "wild"): "natura",
        ("location", "public"): "pubblico",
        ("location", "travel"): "viaggio",
        ("location", "friend"): "ospite",
    }
    for (dim, old), new in pairs.items():
        assert getattr(cfg26, dim)[new].xp == legacy[dim][old]["xp"]
    assert [a["id"] for a in legacy["achievements"]] == [a.code for a in cfg26.achievements]
    for old, new in zip(legacy["achievements"], cfg26.achievements, strict=True):
        assert new.title == old["title"]
        assert new.hidden == old.get("hidden", False)


def _ach(**cond):
    return {"code": "x", "title": "x", "emoji": "x", "condition": cond}


def test_supported_flag_enforced():
    with pytest.raises(ValidationError):
        AchievementDef.model_validate({**_ach(type="total_poops", count=1), "supported": False})
    far = _ach(type="distance_from_home_km", km=20)
    with pytest.raises(ValidationError):
        AchievementDef.model_validate({**far, "supported": True})
    assert AchievementDef.model_validate({**far, "supported": False}).supported is False


def test_countries_are_enabled_per_season_and_must_say_so():
    with pytest.raises(ValidationError, match="supported must be set"):
        AchievementDef.model_validate(_ach(type="countries", count=3))
    off = AchievementDef.model_validate({**_ach(type="countries", count=3), "supported": False})
    on = AchievementDef.model_validate({**_ach(type="countries", count=3), "supported": True})
    assert (off.supported, on.supported) == (False, True)


def test_only_2027_enables_the_countries_trophies(cfg26, cfg27):
    for cfg, expected in ((cfg26, False), (cfg27, True)):
        ladder = [a for a in cfg.achievements if a.condition.type == "countries"]
        assert [a.code for a in ladder] == ["geo_world", "geo_world_8"]
        assert all(a.supported is expected for a in ladder)


def test_unknown_condition_type_rejected():
    with pytest.raises(ValidationError):
        AchievementDef.model_validate(_ach(type="type_soft", count=3))


def _raw(year=2026):
    return json.loads((SEASONS_DIR / f"{year}.json").read_text(encoding="utf-8"))


def test_unknown_code_rejected():
    raw = _raw()
    raw["achievements"][0]["condition"] = {"type": "size_count", "code": "XL", "count": 1}
    with pytest.raises(ValidationError, match="unknown size_count"):
        SeasonConfig.model_validate(raw)


def test_duplicate_code_rejected():
    raw = _raw()
    raw["achievements"].append(raw["achievements"][0])
    with pytest.raises(ValidationError, match="duplicate"):
        SeasonConfig.model_validate(raw)


def test_date_outside_season_rejected():
    raw = _raw(2027)
    raw["year"] = 2028
    with pytest.raises(ValidationError, match="outside season"):
        SeasonConfig.model_validate(raw)


@pytest.mark.parametrize("year", [2026, 2027])
def test_every_season_has_a_rank_ladder_starting_at_level_one(year):
    ranks = load_season_config(year).level_curve.ranks
    assert ranks[0].min_level == 1
    assert [r.min_level for r in ranks] == sorted({r.min_level for r in ranks})
    assert "Poop Master" in [r.title for r in ranks]


def test_season_without_ranks_is_rejected():
    raw = _raw()
    raw["level_curve"].pop("ranks")
    with pytest.raises(ValidationError, match="ranks"):
        SeasonConfig.model_validate(raw)


@pytest.mark.parametrize(
    "ranks",
    [
        [{"min_level": 2, "title": "a"}],
        [{"min_level": 1, "title": "a"}, {"min_level": 1, "title": "b"}],
        [
            {"min_level": 1, "title": "a"},
            {"min_level": 5, "title": "b"},
            {"min_level": 3, "title": "c"},
        ],
        [{"min_level": 1, "title": ""}],
        [{"min_level": 0, "title": "a"}],
    ],
)
def test_malformed_rank_ladders_are_rejected(ranks):
    with pytest.raises(ValidationError):
        LevelCurve.model_validate({"ranks": ranks})
