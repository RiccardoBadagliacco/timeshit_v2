from __future__ import annotations

import datetime as dt
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SEASONS_DIR = Path(__file__).parent / "seasons"
HOME_LOCATION = "casa"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Category(_Strict):
    label: str
    emoji: str
    xp: int = 0


class SizeCategory(Category):
    weight_g: int = Field(gt=0)


class Rank(_Strict):
    min_level: int = Field(ge=1)
    title: str = Field(min_length=1)


class LevelCurve(_Strict):
    kind: Literal["linear"] = "linear"
    xp_per_level: int = Field(default=100, gt=0)
    ranks: list[Rank] = []

    @model_validator(mode="after")
    def _ladder(self) -> LevelCurve:
        levels = [r.min_level for r in self.ranks]
        if levels and levels[0] != 1:
            raise ValueError("ranks must start at level 1")
        if any(a >= b for a, b in zip(levels, levels[1:], strict=False)):
            raise ValueError("ranks must be in strictly ascending level order")
        return self


class BucketMilestone(_Strict):
    kg: float = Field(gt=0)
    label: str
    emoji: str


class BucketConfig(_Strict):
    target_kg: float = Field(gt=0)
    milestones: list[BucketMilestone] = []


class LegacyInfo(_Strict):
    source: str
    pellets_consistency_xp: int
    pellets_note: str


class TotalPoopsCond(_Strict):
    type: Literal["total_poops"]
    count: int = Field(gt=0)


class ConsistencyCountCond(_Strict):
    type: Literal["consistency_count"]
    code: str
    count: int = Field(gt=0)


class SizeCountCond(_Strict):
    type: Literal["size_count"]
    code: str
    count: int = Field(gt=0)


class LocationCountCond(_Strict):
    type: Literal["location_count"]
    code: str
    count: int = Field(gt=0)


class ShapeCountCond(_Strict):
    type: Literal["shape_count"]
    code: str
    count: int = Field(gt=0)


class TimeRangeCond(_Strict):
    """Inclusive on both ends; start > end wraps over midnight (legacy semantics)."""

    type: Literal["time_range"]
    start: dt.time
    end: dt.time


class DateCond(_Strict):
    type: Literal["date"]
    date: dt.date
    holiday: str | None = None


class DailyStreakCond(_Strict):
    type: Literal["daily_streak"]
    days: int = Field(gt=0)


class UniqueLocationsCond(_Strict):
    """Distinct places by coordinates rounded to `precision` decimals (3 ~ 110 m)."""

    type: Literal["unique_locations"]
    count: int = Field(gt=0)
    precision: int = Field(default=3, ge=0, le=6)


class PoopsInOneDayCond(_Strict):
    type: Literal["poops_in_one_day"]
    count: int = Field(gt=0)


class WeekendPoopsCond(_Strict):
    type: Literal["weekend_poops"]
    count: int = Field(gt=0)


class DaysWithoutPoopCond(_Strict):
    """Full local days with no entry between two consecutive entries."""

    type: Literal["days_without_poop"]
    days: int = Field(gt=0)


class MaxMinutesBetweenCond(_Strict):
    """Two consecutive entries at most `minutes` apart."""

    type: Literal["max_minutes_between_two_poops"]
    minutes: int = Field(gt=0)


class UniqueConsistencyInDayCond(_Strict):
    type: Literal["unique_consistency_in_day"]
    count: int = Field(gt=0)


class CountriesCond(_Strict):
    """Distinct `country_code` among the user's season entries (resolved offline from GeoNames)."""

    type: Literal["countries"]
    count: int = Field(gt=0)


class DistanceFromHomeCond(_Strict):
    type: Literal["distance_from_home_km"]
    km: float = Field(gt=0)


Condition = Annotated[
    TotalPoopsCond
    | ConsistencyCountCond
    | SizeCountCond
    | LocationCountCond
    | ShapeCountCond
    | TimeRangeCond
    | DateCond
    | DailyStreakCond
    | UniqueLocationsCond
    | PoopsInOneDayCond
    | WeekendPoopsCond
    | DaysWithoutPoopCond
    | MaxMinutesBetweenCond
    | UniqueConsistencyInDayCond
    | CountriesCond
    | DistanceFromHomeCond,
    Field(discriminator="type"),
]

# Never evaluated, in any season.
UNSUPPORTED_CONDITION_TYPES: frozenset[str] = frozenset({"distance_from_home_km"})
# Evaluated only in the seasons whose JSON declares `"supported": true` for them. 2026 is frozen and
# keeps them false: its places were resolved after the fact and its trophies are never recomputed.
SEASON_GATED_CONDITION_TYPES: frozenset[str] = frozenset({"countries"})


class AchievementDef(_Strict):
    code: str = Field(min_length=1)
    title: str
    emoji: str
    description: str = ""
    hidden: bool = False
    sort: int = 0
    condition: Condition
    supported: bool = True

    @model_validator(mode="after")
    def _supported_matches_condition(self) -> AchievementDef:
        kind = self.condition.type
        if kind in SEASON_GATED_CONDITION_TYPES:
            if "supported" not in self.model_fields_set:
                raise ValueError(f"{self.code}: supported must be set for condition {kind}")
            return self
        expected = kind not in UNSUPPORTED_CONDITION_TYPES
        if self.supported != expected:
            raise ValueError(f"{self.code}: supported must be {expected} for condition {kind}")
        return self


class SeasonConfig(_Strict):
    year: int
    timezone: str = "Europe/Rome"
    base_xp: int
    consistency: dict[str, Category]
    size: dict[str, SizeCategory]
    shape: dict[str, Category]
    location: dict[str, Category]
    default_weight_g: int = Field(default=180, gt=0)
    level_curve: LevelCurve = LevelCurve()
    water_goal_ml: int = Field(default=2000, gt=0)
    bucket: BucketConfig
    legacy: LegacyInfo | None = None
    achievements: list[AchievementDef]

    @field_validator("timezone")
    @classmethod
    def _valid_tz(cls, v: str) -> str:
        ZoneInfo(v)
        return v

    @model_validator(mode="after")
    def _check_refs(self) -> SeasonConfig:
        if not self.level_curve.ranks:
            raise ValueError("level_curve.ranks is required")
        codes = [a.code for a in self.achievements]
        dupes = {c for c in codes if codes.count(c) > 1}
        if dupes:
            raise ValueError(f"duplicate achievement codes: {sorted(dupes)}")
        dims = {
            "consistency_count": self.consistency,
            "size_count": self.size,
            "location_count": self.location,
            "shape_count": self.shape,
        }
        for a in self.achievements:
            c = a.condition
            if c.type in dims and c.code not in dims[c.type]:
                raise ValueError(f"{a.code}: unknown {c.type} code {c.code!r}")
            if c.type == "date" and c.date.year != self.year:
                raise ValueError(f"{a.code}: date {c.date} outside season {self.year}")
        return self

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    def achievement(self, code: str) -> AchievementDef:
        for a in self.achievements:
            if a.code == code:
                return a
        raise KeyError(code)


class SeasonConfigNotFound(LookupError):
    pass


def available_seasons() -> list[int]:
    return sorted(int(p.stem) for p in SEASONS_DIR.glob("*.json") if p.stem.isdigit())


@lru_cache
def load_season_config(year: int) -> SeasonConfig:
    path = SEASONS_DIR / f"{int(year)}.json"
    if not path.is_file():
        raise SeasonConfigNotFound(year)
    cfg = SeasonConfig.model_validate_json(path.read_text(encoding="utf-8"))
    if cfg.year != year:
        raise ValueError(f"{path.name} declares year {cfg.year}")
    return cfg
