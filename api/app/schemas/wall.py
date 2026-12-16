import datetime as dt
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.arena import PlayerOut


class WallTotalsOut(BaseModel):
    logs: int
    kg: float
    players: int


class WallEntryOut(BaseModel):
    user: PlayerOut
    value: float
    display: str = Field(description='The value as shown: "504", "109,2 kg", "±3,4h", "71%".')
    detail: list[str] = Field(
        description="Country codes (passaporto) or city names (globetrotter)."
    )


class WallPlaceOut(BaseModel):
    rank: Literal[1, 2, 3]
    entries: list[WallEntryOut] = Field(description="Everyone tied on this rank.")


class WallAwardOut(BaseModel):
    code: str
    title: str
    icon: str = Field(description="Stable kebab-case icon key, drawn by the client.")
    subtitle: str
    podium: list[WallPlaceOut] = Field(
        description="Up to three rank groups; empty if nobody qualifies."
    )


class WallCategoryOut(BaseModel):
    code: str
    title: str
    icon: str = Field(description="Stable kebab-case icon key, drawn by the client.")
    awards: list[WallAwardOut]


class WallMvpOut(BaseModel):
    user: PlayerOut
    golds: int
    podiums: int


class WallOut(BaseModel):
    season: int
    seasons: list[int] = Field(description="Years with an award set, ascending.")
    as_of: dt.date | None = Field(description="Last local day with a log in the season.")
    totals: WallTotalsOut
    categories: list[WallCategoryOut]
    mvp: WallMvpOut | None
