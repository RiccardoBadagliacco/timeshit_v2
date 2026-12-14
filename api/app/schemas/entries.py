from __future__ import annotations

import datetime as dt
import unicodedata
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.schemas.achievements import TargetOut

# Bidi controls and zero-width characters: invisible, yet they reorder or hide text in other
# users' clients and in the bot messages the note ends up in. U+200D (ZWJ) stays allowed because
# composed emoji need it and it cannot reorder text.
_INVISIBLE = frozenset(
    chr(c)
    for c in (
        0x200B, 0x200C, 0x200E, 0x200F, *range(0x202A, 0x202F), *range(0x2066, 0x206A), 0xFEFF
    )
)


def _plain_text(value: str) -> str:
    if any(unicodedata.category(ch) == "Cc" or ch in _INVISIBLE for ch in value):
        raise ValueError("control and invisible formatting characters are not allowed")
    return value


Code = Annotated[str, StringConstraints(min_length=1, max_length=32)]
Tag = Annotated[str, StringConstraints(min_length=1, max_length=24), AfterValidator(_plain_text)]
Note = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=280), AfterValidator(_plain_text)
]

MAX_TAGS = 5
MAX_DURATION_S = 3600
MAX_ACCURACY_M = 100_000


class EntryCreate(BaseModel):
    """Body of POST /entries. Unknown fields (occurred_at, user_id, ...) are dropped on purpose:
    the server owns time and identity."""

    consistency: Code
    size: Code
    shape: Code | None = None
    location: Code
    note: Note | None = None
    note_private: bool = False
    tags: list[Tag] = Field(default_factory=list, max_length=MAX_TAGS)
    duration_s: int | None = Field(default=None, ge=0, le=MAX_DURATION_S)
    lat: float | None = Field(default=None, ge=-90, le=90, allow_inf_nan=False)
    lng: float | None = Field(default=None, ge=-180, le=180, allow_inf_nan=False)
    accuracy: int | None = Field(default=None, ge=0, le=MAX_ACCURACY_M)

    @field_validator("note")
    @classmethod
    def _blank_note_is_none(cls, v: str | None) -> str | None:
        return v or None

    @field_validator("tags")
    @classmethod
    def _unique_tags(cls, v: list[str]) -> list[str]:
        return list(dict.fromkeys(v))

    @model_validator(mode="after")
    def _coordinates_travel_together(self) -> EntryCreate:
        if (self.lat is None) != (self.lng is None):
            raise ValueError("lat and lng must be sent together")
        if self.accuracy is not None and self.lat is None:
            raise ValueError("accuracy requires lat and lng")
        return self


class EntryOut(BaseModel):
    """An entry of the caller: coordinates and private notes are theirs to see."""

    id: int
    season: int
    occurred_at: dt.datetime
    local_date: dt.date
    consistency: str
    size: str
    shape: str | None
    location: str
    note: str | None
    note_private: bool
    tags: list[str]
    duration_s: int | None
    lat: float | None
    lng: float | None
    accuracy: int | None
    xp: int
    weight_g: int


class UnlockOut(BaseModel):
    code: str
    title: str
    emoji: str


class ProgressOut(BaseModel):
    level: int
    xp_in_level: int
    xp_for_next: int
    season_xp: int
    total: int
    streak_cur: int


class EntryCreated(BaseModel):
    entry: EntryOut
    xp: int
    new_unlocks: list[UnlockOut]
    progress: ProgressOut
    level_up: bool
    previous_level: int
    rank_title: str
    targets: list[TargetOut]


class EntryList(BaseModel):
    """Entries of the month, newest first."""

    season: int
    month: int
    entries: list[EntryOut]


class DayCount(BaseModel):
    date: dt.date
    count: int


class MonthKpi(BaseModel):
    total: int
    active_days: int
    max_in_day: int


class EntryDays(BaseModel):
    season: int
    month: int
    days: list[DayCount]
    kpi: MonthKpi
