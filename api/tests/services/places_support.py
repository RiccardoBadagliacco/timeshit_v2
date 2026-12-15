"""Seeding helpers of the offline city lookup tests."""

import datetime as dt

from sqlalchemy.orm import Session

from app.models import AppUser, GeoCity, PoopEntry
from app.services.seasons import season_by_year

MILANO = (3173435, "Milan", "Milano", "IT", 45.46427, 9.18951)
COMO = (3178229, "Como", None, "IT", 45.80819, 9.08320)
ROMA = (3169070, "Rome", "Roma", "IT", 41.89193, 12.51133)
VENTIMIGLIA = (3164418, "Ventimiglia", None, "IT", 43.79123, 7.60777)
MENTON = (2994135, "Menton", None, "FR", 43.77446, 7.50030)
PARIGI = (2988507, "Paris", "Parigi", "FR", 48.85341, 2.34880)
MADRID = (3117735, "Madrid", None, "ES", 40.4165, -3.70256)
CITIES = (MILANO, COMO, ROMA, VENTIMIGLIA, MENTON, PARIGI, MADRID)

WHEN = dt.datetime(2027, 3, 10, 10, 0, tzinfo=dt.UTC)


def add_cities(session: Session, cities=CITIES) -> None:
    session.add_all(
        GeoCity(
            geoname_id=gid,
            name=name,
            name_it=name_it,
            country_code=cc,
            lat=lat,
            lng=lng,
            population=100_000,
        )
        for gid, name, name_it, cc, lat, lng in cities
    )
    session.flush()


def add_user(session: Session, telegram_id: int = 777) -> AppUser:
    user = AppUser(telegram_id=telegram_id, is_member=True)
    session.add(user)
    session.flush()
    return user


def add_entry(
    session: Session,
    user: AppUser,
    when: dt.datetime,
    *,
    lat: float | None = None,
    lng: float | None = None,
    country: str | None = None,
    year: int | None = None,
) -> PoopEntry:
    entry = PoopEntry(
        user_id=user.id,
        season_id=season_by_year(session, year or when.year).id,
        occurred_at=when,
        consistency="normale",
        size="media",
        location="lavoro",
        xp_awarded=30,
        weight_g=180,
        lat=lat,
        lng=lng,
        country_code=country,
    )
    session.add(entry)
    session.flush()
    return entry
