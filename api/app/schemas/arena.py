import uuid
from typing import Literal

from pydantic import BaseModel

from app.schemas.me import ProfileOut

Winner = Literal["me", "opponent", "tie"]


class PlayerOut(ProfileOut):
    """What other players may see of a player. `handle` is opaque and is what /arena/duel takes."""

    handle: uuid.UUID


class ArenaMilestoneOut(BaseModel):
    kg: float
    label: str
    emoji: str
    reached: bool
    remaining_kg: float


class ArenaBucketOut(BaseModel):
    """The shared bucket: the kg of every active player of the season, summed."""

    total_kg: float
    target_kg: float
    progress: float
    entries: int
    players: int
    milestones: list[ArenaMilestoneOut]
    milestones_reached: int
    milestones_total: int
    last_milestone: ArenaMilestoneOut | None
    next_milestone: ArenaMilestoneOut | None


class LeaderboardRowOut(BaseModel):
    rank: int
    user: PlayerOut
    kg: float
    entries: int
    xp: int
    level: int
    share_pct: float | None
    is_me: bool


class RivalOut(BaseModel):
    """The player next to the caller in the ranking, and the kg between them.

    `above` is the one to overtake, `below` the one chasing. `goal` is the copy hint: "podium"
    when overtaking puts the caller on the podium, "first_place" when it takes the lead,
    "defend" when the caller is ahead.
    """

    user: PlayerOut
    rank: int
    kg: float
    gap_kg: float
    direction: Literal["above", "below"]
    goal: Literal["podium", "first_place", "overtake", "defend"]
    progress: float


class ArenaOut(BaseModel):
    season: int
    bucket: ArenaBucketOut
    leaderboard: list[LeaderboardRowOut]
    rank: int | None
    players: int
    podium_gap_kg: float | None
    rival: RivalOut | None
    chaser: RivalOut | None


class DuelSideOut(BaseModel):
    user: PlayerOut
    rank: int | None
    kg: float
    entries: int
    xp: int
    level: int
    streak_max: int


class DuelWinsOut(BaseModel):
    kg: Winner
    entries: Winner
    xp: Winner
    streak_max: Winner


class DuelScoreOut(BaseModel):
    me: int
    opponent: int


class DuelOut(BaseModel):
    season: int
    me: DuelSideOut
    opponent: DuelSideOut
    wins: DuelWinsOut
    score: DuelScoreOut
    gap_kg: float
    progress: float
