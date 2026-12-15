import datetime as dt

from pydantic import BaseModel, Field

from app.schemas.arena import PlayerOut


class StatsTotalsOut(BaseModel):
    logs: int
    kg: float
    players: int
    active_days: int = Field(description="Local days with at least one log.")
    logs_per_day: float = Field(description="Logs over the days of the season so far.")
    avg_weight_g: int = Field(description="Mean weight of one log, in grams.")


class StatsPlayerOut(BaseModel):
    user: PlayerOut
    logs: int
    kg: float
    share_pct: float = Field(description="Share of the group's logs, in percent.")
    logs_per_day: float
    streak_max: int
    normal_pct: float = Field(description="Share of the player's logs with a normal consistency.")
    last_log: dt.date | None = Field(description="Local day of the player's latest log.")


class DistributionOut(BaseModel):
    code: str
    count: int
    pct: float = Field(description="Share of the logs that carry this kind of code, in percent.")


class StatsMonthOut(BaseModel):
    month: str = Field(description="YYYY-MM, local time.")
    logs: int
    kg: float


class StatsCountryOut(BaseModel):
    code: str
    count: int


class StatsCityOut(BaseModel):
    name: str
    country_code: str
    count: int


class StatsRecordOut(BaseModel):
    code: str
    title: str
    user: PlayerOut | None = Field(description="Null for records of the whole group.")
    value: float
    display: str = Field(description='The value as shown: "7", "05:12".')
    date: dt.date | None


class StatsOut(BaseModel):
    season: int
    as_of: dt.date | None = Field(description="Last local day with a log in the season.")
    totals: StatsTotalsOut
    players: list[StatsPlayerOut] = Field(description="Most logs first.")
    consistency: list[DistributionOut]
    size: list[DistributionOut]
    location: list[DistributionOut]
    shape: list[DistributionOut] = Field(description="Only logs that carry a shape.")
    by_hour: list[int] = Field(description="Logs per local hour of day, 24 values.")
    by_weekday: list[int] = Field(description="Logs per local weekday, Monday first, 7 values.")
    by_month: list[StatsMonthOut] = Field(
        description="Every month from the first to the last with a log, ascending."
    )
    countries: list[StatsCountryOut] = Field(description="Most logs first.")
    cities: list[StatsCityOut] = Field(description="Top 10, suburbs folded into their metro.")
    records: list[StatsRecordOut] = Field(description="Empty when nobody has logged.")
