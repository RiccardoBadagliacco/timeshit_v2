"""Metro areas: the real city a GeoNames town belongs to.

`geo_city` holds every GeoNames place of 1000+ people, so a suburb, a frazione or a nearby town is
a "city" of its own (Ciaculli and Cinisi are not Palermo as far as `PoopEntry.city_id` goes).
Features that count or list cities (the Globetrotter award, the Bollettino) fold each town into its
metro with `metros_of`, so they all agree on what "a city" is.

Rule: the metro of a town is the most populous town of at least `METRO_MIN_POPULATION` people within
`METRO_RADIUS_KM` of it (centre to centre). A town of `METRO_MIN_POPULATION` or more is always its
own metro (Monza stays Monza next to Milano); a town with no such neighbour is its own metro too.
Read-only: nothing is stored, so changing a constant changes every figure at once.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, aliased
from sqlalchemy.orm.util import AliasedClass

from app.models import GeoCity
from app.services.places import KM_PER_DEGREE, MAX_BOX_LATITUDE

METRO_MIN_POPULATION = 100_000
METRO_RADIUS_KM = 30.0
# The latitude box that surely holds every town within the radius, with a hair of margin for the
# difference between the box (latitude of the home town) and the distance (mean latitude).
_BOX_DEGREES = 1.05 * METRO_RADIUS_KM / KM_PER_DEGREE


@dataclass(frozen=True, slots=True)
class Metro:
    geoname_id: int
    name: str
    country_code: str


def _name(city: AliasedClass[GeoCity]):
    return func.coalesce(city.name_it, city.name)


def _metro_query(city_ids: Iterable[int]) -> Select[tuple[int, int, str, str]]:
    home = aliased(GeoCity)
    big = aliased(GeoCity)
    cos_home = func.cos(func.radians(func.least(func.abs(home.lat), MAX_BOX_LATITUDE)))
    half_lng = _BOX_DEGREES / cos_home
    dlat = big.lat - home.lat
    dlng = (big.lng - home.lng) * func.cos(func.radians((big.lat + home.lat) / 2))
    distance_km = KM_PER_DEGREE * func.sqrt(dlat * dlat + dlng * dlng)
    biggest = (
        select(big.geoname_id, _name(big).label("name"), big.country_code)
        .where(
            big.population >= METRO_MIN_POPULATION,
            big.lat.between(home.lat - _BOX_DEGREES, home.lat + _BOX_DEGREES),
            big.lng.between(home.lng - half_lng, home.lng + half_lng),
            distance_km <= METRO_RADIUS_KM,
        )
        .order_by(big.population.desc(), big.geoname_id)
        .limit(1)
        .lateral("biggest")
    )
    return (
        select(
            home.geoname_id,
            func.coalesce(biggest.c.geoname_id, home.geoname_id),
            func.coalesce(biggest.c.name, _name(home)),
            func.coalesce(biggest.c.country_code, home.country_code),
        )
        .select_from(home)
        .outerjoin(biggest, func.coalesce(home.population, 0) < METRO_MIN_POPULATION)
        .where(home.geoname_id.in_(list(city_ids)))
    )


def metros_of(session: Session, city_ids: Iterable[int]) -> dict[int, Metro]:
    """{city_id: its metro} for the given GeoNames ids, in one query on `ix_geo_city_lat_lng`.

    Pass the distinct ids of what is being counted, not every town: the cost is one indexed box
    scan per id. An id that is not in `geo_city` is left out of the result.
    """
    ids = set(city_ids)
    if not ids:
        return {}
    return {
        city_id: Metro(geoname_id=metro_id, name=name, country_code=country_code)
        for city_id, metro_id, name, country_code in session.execute(_metro_query(ids))
    }
