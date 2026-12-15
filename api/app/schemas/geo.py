import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.feed import FeedAuthorOut

GeoScope = Literal["mine", "all"]


class GeoPointOut(BaseModel):
    """A session at its exact position. Carries no accuracy and no internal identifier.

    `note` is null for another player's private note; the caller's own is theirs to read.
    """

    id: uuid.UUID
    author: FeedAuthorOut
    lat: float
    lng: float
    occurred_at: datetime
    local_date: date
    consistency: str
    size: str
    location: str
    xp: int
    note: str | None
    tags: list[str]


class GeoOut(BaseModel):
    season: int
    scope: GeoScope
    points: list[GeoPointOut]
