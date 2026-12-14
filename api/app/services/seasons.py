from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Season


class SeasonNotFound(LookupError):
    pass


# The status column only marks the seeded intent; the date window is what decides which season
# is current, so a deploy before 1 January still serves (and writes to) the running year.
def current_season(session: Session, now: datetime) -> Season:
    season = session.scalar(
        select(Season).where(Season.starts_at <= now, Season.ends_at > now)
    )
    if season is None:
        raise SeasonNotFound("no season covers the current date")
    return season


def season_by_year(session: Session, year: int) -> Season:
    season = session.scalar(select(Season).where(Season.year == year))
    if season is None:
        raise SeasonNotFound(f"season {year} not found")
    return season


def resolve_season(session: Session, year: int | None, now: datetime) -> Season:
    return current_season(session, now) if year is None else season_by_year(session, year)


def is_writable(season: Season, now: datetime) -> bool:
    return season.starts_at <= now < season.ends_at


def list_seasons(session: Session) -> list[Season]:
    return list(session.scalars(select(Season).order_by(Season.year.desc())))
