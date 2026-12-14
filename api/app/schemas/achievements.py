from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.gamification.trophies import AchievementCategory


class CounterOut(BaseModel):
    current: int
    target: int
    label: str


class AchievementOut(BaseModel):
    """One trophy of the season, as the caller sees it.

    A hidden trophy the caller has not unlocked is masked: placeholder text, an opaque
    `secret_<n>` code and category "secret", no counter and no rarity.
    """

    code: str
    category: AchievementCategory
    title: str
    emoji: str
    description: str
    hidden: bool
    supported: bool
    unlocked: bool
    unlocked_at: datetime | None
    source: Literal["legacy", "engine"] | None
    progress: CounterOut | None
    unlocked_by_pct: float | None


class TargetOut(BaseModel):
    """A locked, visible trophy with a counter: "nel mirino"."""

    code: str
    title: str
    emoji: str
    description: str
    category: AchievementCategory
    progress: CounterOut


class AchievementSummary(BaseModel):
    unlocked: int
    total: int


class AchievementsOut(BaseModel):
    season: int
    summary: AchievementSummary
    achievements: list[AchievementOut]
    targets: list[TargetOut]
