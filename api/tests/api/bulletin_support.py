"""Seeding helpers of the Bollettino and Promemoria tests."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models import AppUser, GeoCity, PoopEntry
from app.services.seasons import season_by_year

ROME = ZoneInfo("Europe/Rome")


def at(year: int, month: int, day: int, hour: int = 12, minute: int = 0) -> datetime:
    """A Rome wall-clock time as the aware instant the API stores."""
    return datetime(year, month, day, hour, minute, tzinfo=ROME).astimezone(UTC)


def log(
    session: Session,
    user: AppUser,
    when: datetime,
    *,
    year: int | None = None,
    consistency: str = "normale",
    size: str = "media",
    shape: str | None = None,
    weight_g: int = 180,
    xp: int = 30,
    lat: float | None = None,
    lng: float | None = None,
    city_id: int | None = None,
    country: str | None = None,
    deleted: bool = False,
) -> PoopEntry:
    season = season_by_year(session, year or when.astimezone(ROME).year)
    entry = PoopEntry(
        user_id=user.id,
        season_id=season.id,
        occurred_at=when,
        consistency=consistency,
        size=size,
        shape=shape,
        location="casa",
        xp_awarded=xp,
        weight_g=weight_g,
        lat=lat,
        lng=lng,
        city_id=city_id,
        country_code=country,
    )
    if deleted:
        entry.deleted_at = when
        entry.deleted_by = "user"
    session.add(entry)
    session.flush()
    return entry


def add_city(
    session: Session,
    geoname_id: int,
    name: str,
    country: str,
    *,
    name_it: str | None = None,
    lat: float = 45.0,
    lng: float = 9.0,
    population: int = 1_000,
) -> GeoCity:
    # Below the metro size on purpose: towns only fold into each other when a test makes them big.
    city = GeoCity(
        geoname_id=geoname_id,
        name=name,
        name_it=name_it,
        country_code=country,
        lat=lat,
        lng=lng,
        population=population,
    )
    session.add(city)
    session.flush()
    return city
