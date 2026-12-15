from __future__ import annotations

import datetime as dt
import math
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.clock import get_now
from app.models import GeoCity, PoopEntry

BOX_DEGREES = 0.3
MAX_DISTANCE_KM = 30.0
EARTH_RADIUS_KM = 6371.0088
# Past this latitude cos() is ~0 and the longitude box would cover the whole circle of latitude.
MAX_BOX_LATITUDE = 89.0
KM_PER_DEGREE = 111.32
# A town "covers" about URBAN_KM_PER_SQRT_POP * sqrt(population) km around its centre (London ~12,
# Milano ~4.7, a 5k village ~0.3), so a point inside a big city is not given to a suburb's centroid.
URBAN_KM_PER_SQRT_POP = 0.004
MAX_URBAN_RADIUS_KM = 20.0


@dataclass(frozen=True, slots=True)
class Place:
    city_id: int
    country_code: str


def _equirectangular_km(lat: float, lng: float, city_lat: float, city_lng: float) -> float:
    mean_lat = math.radians((lat + city_lat) / 2)
    dx = math.radians(city_lng - lng) * math.cos(mean_lat)
    dy = math.radians(city_lat - lat)
    return EARTH_RADIUS_KM * math.hypot(dx, dy)


def nearest_place(session: Session, lat: float, lng: float) -> Place | None:
    """The GeoNames town whose area the point falls in (or is closest to), within `MAX_DISTANCE_KM`.

    One query on `ix_geo_city_lat_lng`: a latitude box of +-0.3 degrees (33 km, wider than the
    radius) and a longitude box widened by 1/cos(lat). Each candidate is ranked by its distance
    minus an urban radius grown from its population, so a point in central London goes to London
    rather than a borough centroid, while a point in a small town still goes to that town; ties
    (several towns covering the point) go to the most populous.
    The antimeridian is not wrapped: no city of the group is anywhere near it.
    Near a border the closest city can lie in the other country; that is accepted.
    """
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0):
        return None
    cos_lat = math.cos(math.radians(min(abs(lat), MAX_BOX_LATITUDE)))
    half_lng = BOX_DEGREES / cos_lat
    dlat = GeoCity.lat - lat
    dlng = (GeoCity.lng - lng) * cos_lat
    distance_km = KM_PER_DEGREE * func.sqrt(dlat * dlat + dlng * dlng)
    urban_km = func.least(
        MAX_URBAN_RADIUS_KM, URBAN_KM_PER_SQRT_POP * func.sqrt(func.coalesce(GeoCity.population, 0))
    )
    row = session.execute(
        select(GeoCity.geoname_id, GeoCity.country_code, GeoCity.lat, GeoCity.lng)
        .where(
            GeoCity.lat.between(lat - BOX_DEGREES, lat + BOX_DEGREES),
            GeoCity.lng.between(lng - half_lng, lng + half_lng),
            distance_km <= MAX_DISTANCE_KM,
        )
        .order_by(
            func.greatest(0.0, distance_km - urban_km),
            GeoCity.population.desc().nulls_last(),
            GeoCity.geoname_id,
        )
        .limit(1)
    ).one_or_none()
    if row is None or _equirectangular_km(lat, lng, row.lat, row.lng) > MAX_DISTANCE_KM:
        return None
    return Place(city_id=row.geoname_id, country_code=row.country_code)


def resolve_place(session: Session, entry: PoopEntry, now: dt.datetime | None = None) -> None:
    """Fill city_id, country_code and geo_resolved_at from the entry's lat/lng.

    create_entry calls it on the new, not yet added entry, so the values go out with its INSERT.
    An entry without coordinates, or with no city within 30 km (or an empty `geo_city`), is left
    exactly as it is: unresolved, so a later dataset load plus the backfill can still fill it.
    """
    if entry.lat is None or entry.lng is None:
        return
    place = nearest_place(session, entry.lat, entry.lng)
    if place is None:
        return
    entry.city_id = place.city_id
    entry.country_code = place.country_code
    entry.geo_resolved_at = now or get_now()
