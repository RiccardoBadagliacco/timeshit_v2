import datetime as dt
from typing import Annotated, Literal

from pydantic import BaseModel, Field

TeamKey = Literal["a", "b"]
ChallengeStatus = Literal["active", "closed"]
ChallengeWinner = Literal["a", "b", "draw"]


class ChallengeTeamOut(BaseModel):
    key: TeamKey
    name: str
    score: int = Field(description="Already scaled by big/small when the teams differ in size.")
    size: int
    mine: bool


class ChallengeOut(BaseModel):
    """One challenge week. `winner` is null until the week is closed."""

    week_start: dt.date
    week_end: dt.date
    kind: str
    status: ChallengeStatus
    title: str
    rule: str
    teams: Annotated[list[ChallengeTeamOut], Field(min_length=2, max_length=2)]
    winner: ChallengeWinner | None
