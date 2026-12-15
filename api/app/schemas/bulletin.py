import datetime as dt
from typing import Annotated

from pydantic import BaseModel, Field


class PeakWindowOut(BaseModel):
    """The 2-hour slot [start_hour, end_hour) holding most of the caller's entries."""

    start_hour: int
    end_hour: int
    pct: int = Field(description="Whole percent of the entries that fall in the slot, 0-100.")


class RegularityOut(BaseModel):
    """Score out of 100 over the window from the Monday of the current week to the period end."""

    score: int | None = Field(
        description="Null while days_counted is 0 (the UI shows 'Ancora presto')."
    )
    week_from: dt.date
    week_to: dt.date
    entries: int
    active_days: int
    days_counted: int
    coverage: float = Field(description="Days with an entry over days_counted, 0-1.")
    timing: float = Field(
        description="1 minus the circular spread of first-entry times over 180 min."
    )
    normal: float | None = Field(description="Share of 'normale' among entries with a consistency.")


class BulletinStreakOut(BaseModel):
    current: int
    record: int
    last_gap: dt.date | None = Field(description="Latest day of the window with no entry.")


class BulletinTotalsOut(BaseModel):
    entries: int
    active_days: int
    per_day: float
    weight_g: int
    weight_per_entry_g: float
    xp: int
    xp_per_entry: float
    max_in_day: int
    max_in_day_date: dt.date | None


class BulletinCountOut(BaseModel):
    """Entries per code; a null code is 'non indicata' and comes last."""

    code: str | None
    n: int


class CountryCountOut(BaseModel):
    code: str
    n: int


class CityCountOut(BaseModel):
    geoname_id: int
    name: str
    country_code: str
    n: int
    first_date: dt.date
    last_date: dt.date


class NextTrophyOut(BaseModel):
    code: str
    title: str
    have: int
    target: int
    unlocked: bool


class PlacesOut(BaseModel):
    with_position: int
    without_position: int
    unresolved: int
    countries: list[CountryCountOut]
    cities: list[CityCountOut]
    countries_count: int
    cities_count: int
    next_trophy: NextTrophyOut | None


class BulletinOut(BaseModel):
    """The caller's stats over one season, in Europe/Rome, live entries only."""

    season: int
    period_from: dt.date
    period_to: dt.date
    days_in_period: int
    regularity: RegularityOut
    streak: BulletinStreakOut
    totals: BulletinTotalsOut
    consistency: list[BulletinCountOut]
    size: list[BulletinCountOut]
    shape: list[BulletinCountOut]
    hours: Annotated[list[int], Field(min_length=24, max_length=24)]
    weekdays: Annotated[
        list[int],
        Field(min_length=7, max_length=7, description="Entries per weekday, Monday first."),
    ]
    peak_hour: int | None
    peak_window: PeakWindowOut | None
    places: PlacesOut
