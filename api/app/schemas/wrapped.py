import datetime as dt

from pydantic import BaseModel

from app.schemas.me import ProfileOut


class CountOut(BaseModel):
    code: str
    label: str
    emoji: str | None
    count: int


class FavouritesOut(BaseModel):
    consistency: CountOut | None
    size: CountOut | None
    shape: CountOut | None
    location: CountOut | None


class BreakdownOut(BaseModel):
    """Entries per category code, most used first."""

    consistency: list[CountOut]
    size: list[CountOut]
    shape: list[CountOut]
    location: list[CountOut]


class BusiestDayOut(BaseModel):
    date: dt.date
    count: int


class BusiestMonthOut(BaseModel):
    month: int
    count: int


class BusiestHourOut(BaseModel):
    hour: int
    count: int


class TopTrophyOut(BaseModel):
    """The caller's rarest unlock of the season."""

    code: str
    title: str
    emoji: str
    description: str
    unlocked_at: dt.datetime
    unlocked_by_pct: float | None


class BeatsOut(BaseModel):
    """Percent of the other players the caller is strictly ahead of."""

    kg: float
    entries: float
    xp: float
    streak_max: float


class GroupOut(BaseModel):
    """Aggregates over the season's active players: no individual data."""

    players: int
    total_kg: float
    total_entries: int
    avg_kg: float
    avg_entries: float


class WrappedOut(BaseModel):
    """Yearly recap of the caller. Day, month and hour are Europe/Rome local time."""

    season: int
    partial: bool
    user: ProfileOut
    total: int
    kg: float
    bucket_share_pct: float | None
    xp: int
    level: int
    rank_title: str
    trophies_unlocked: int
    trophies_total: int
    top_trophy: TopTrophyOut | None
    streak_max: int
    active_days: int
    busiest_day: BusiestDayOut | None
    busiest_month: BusiestMonthOut | None
    busiest_hour: BusiestHourOut | None
    favourites: FavouritesOut
    breakdown: BreakdownOut
    rank: int | None
    players: int
    podium_gap_kg: float | None
    beats_pct: BeatsOut | None
    group: GroupOut
