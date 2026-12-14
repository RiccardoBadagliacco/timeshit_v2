from typing import Literal

from pydantic import BaseModel


class CategoryOut(BaseModel):
    code: str
    label: str
    emoji: str
    xp: int


class SizeOut(CategoryOut):
    weight_g: int


class MilestoneOut(BaseModel):
    kg: float
    label: str
    emoji: str


class BucketOut(BaseModel):
    target_kg: float
    milestones: list[MilestoneOut]


class LevelCurveOut(BaseModel):
    kind: Literal["linear"]
    xp_per_level: int


class ConfigOut(BaseModel):
    season: int
    timezone: str
    base_xp: int
    default_weight_g: int
    water_goal_ml: int
    consistency: list[CategoryOut]
    size: list[SizeOut]
    shape: list[CategoryOut]
    location: list[CategoryOut]
    bucket: BucketOut
    level_curve: LevelCurveOut
