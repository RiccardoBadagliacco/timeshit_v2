"""Presentation-side view of the achievement catalogue: category, measurable progress, targets.

Pure like the engine: the replay that measures progress stays in `engine.progress`; this module
only decides which achievements can be measured, how to label them and which locked ones are
closest to being earned.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from typing import Literal

from app.gamification.config import (
    UNSUPPORTED_CONDITION_TYPES,
    AchievementDef,
    SeasonConfig,
)
from app.gamification.engine import EntryFact, progress

AchievementCategory = Literal[
    "totals",
    "consistency",
    "size",
    "location",
    "geo",
    "time",
    "streak",
    "combo",
    "special",
    "secret",
]

CATEGORY_BY_CONDITION: dict[str, AchievementCategory] = {
    "total_poops": "totals",
    "consistency_count": "consistency",
    "shape_count": "consistency",
    "size_count": "size",
    "location_count": "location",
    "unique_locations": "geo",
    "distance_from_home_km": "geo",
    "countries": "geo",
    "time_range": "time",
    "weekend_poops": "time",
    "daily_streak": "streak",
    "days_without_poop": "streak",
    "poops_in_one_day": "combo",
    "unique_consistency_in_day": "combo",
    "max_minutes_between_two_poops": "combo",
    "date": "special",
}

# Yes/no conditions: there is no counter to show, only locked or unlocked.
BINARY_CONDITION_TYPES: frozenset[str] = frozenset(
    {"time_range", "date", "max_minutes_between_two_poops"}
)

SECRET_CATEGORY: AchievementCategory = "secret"
SECRET_TITLE = "??? Segreto"
SECRET_DESCRIPTION = "Obiettivo segreto — continua a giocare!"
SECRET_EMOJI = "❓"

TARGETS_LIMIT = 3

_FIXED_LABELS = {
    "total_poops": "Log totali",
    "daily_streak": "Streak di giorni",
    "unique_locations": "Luoghi diversi",
    "countries": "Paesi diversi",
    "poops_in_one_day": "Log in un giorno",
    "weekend_poops": "Log nel weekend",
    "days_without_poop": "Giorni di stop",
    "unique_consistency_in_day": "Consistenze diverse in un giorno",
}
_DIMENSION_BY_COUNT_TYPE = {
    "consistency_count": "consistency",
    "size_count": "size",
    "location_count": "location",
    "shape_count": "shape",
}


@dataclass(frozen=True, slots=True)
class Progress:
    current: int
    target: int
    label: str


def category_of(ach: AchievementDef) -> AchievementCategory:
    return CATEGORY_BY_CONDITION[ach.condition.type]


def is_measurable(ach: AchievementDef) -> bool:
    kind = ach.condition.type
    return (
        ach.supported
        and kind not in BINARY_CONDITION_TYPES
        and kind not in UNSUPPORTED_CONDITION_TYPES
    )


def progress_label(cfg: SeasonConfig, ach: AchievementDef) -> str:
    cond = ach.condition
    dimension = _DIMENSION_BY_COUNT_TYPE.get(cond.type)
    if dimension is not None:
        return getattr(cfg, dimension)[cond.code].label
    return _FIXED_LABELS[cond.type]


def trophy_progress(
    cfg: SeasonConfig, entries: Sequence[EntryFact], unlocked: Collection[str]
) -> dict[str, Progress]:
    """Counter of every measurable achievement; unlocked ones always read as complete.

    An unlock can outlive the entries that earned it (legacy imports), so the unlock wins over
    the replay.
    """
    measured = progress(cfg, entries)
    result: dict[str, Progress] = {}
    for ach in cfg.achievements:
        if not is_measurable(ach):
            continue
        current, target = measured[ach.code]
        if ach.code in unlocked:
            current = target
        result[ach.code] = Progress(min(current, target), target, progress_label(cfg, ach))
    return result


def pick_targets(
    cfg: SeasonConfig,
    prog: dict[str, Progress],
    unlocked: Collection[str],
    limit: int = TARGETS_LIMIT,
) -> list[AchievementDef]:
    """The locked, visible achievements closest to done: highest ratio, then fewest steps left."""
    candidates = [
        a
        for a in cfg.achievements
        if not a.hidden
        and a.code not in unlocked
        and a.code in prog
        and prog[a.code].current < prog[a.code].target
    ]
    candidates.sort(
        key=lambda a: (
            -prog[a.code].current / prog[a.code].target,
            prog[a.code].target - prog[a.code].current,
            a.sort,
        )
    )
    return candidates[:limit]
