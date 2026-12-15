import uuid
from datetime import date, datetime
from typing import Literal, get_args

from pydantic import BaseModel

from app.schemas.arena import PlayerOut

# The reaction buttons of the Bacheca mockup; the web app draws an icon per code.
ReactionCode = Literal["flush", "rispetto", "naso"]
REACTIONS: tuple[str, ...] = get_args(ReactionCode)


class FeedAuthorOut(PlayerOut):
    is_me: bool


class ReactionOut(BaseModel):
    emoji: ReactionCode
    count: int
    mine: bool


class FeedItemOut(BaseModel):
    """A group post. Carries no coordinates, no private note and no internal identifier."""

    id: uuid.UUID
    author: FeedAuthorOut
    occurred_at: datetime
    local_date: date
    consistency: str
    size: str
    shape: str | None
    location: str
    xp: int
    note: str | None
    tags: list[str]
    reactions: list[ReactionOut]


class FeedOut(BaseModel):
    season: int
    items: list[FeedItemOut]
    next_cursor: str | None


class ReactionsOut(BaseModel):
    id: uuid.UUID
    reactions: list[ReactionOut]
