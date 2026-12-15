"""Synthetic `geo_city` rows (name, name_it, country, lat, lng, population) of the metro tests."""

from sqlalchemy.orm import Session

from app.models import GeoCity

PALERMO = (2523920, "Palermo", None, "IT", 38.11582, 13.35976, 650_000)
CIACULLI = (6541300, "Ciaculli", None, "IT", 38.0833, 13.4167, 2_000)
CINISI = (2525186, "Cinisi", None, "IT", 38.1561, 13.1050, 12_000)
MENFI = (2524413, "Menfi", None, "IT", 37.6036, 12.9690, 12_000)
AGRIGENTO = (2525447, "Agrigento", None, "IT", 37.3110, 13.5765, 58_000)
MILANO = (3173435, "Milan", "Milano", "IT", 45.46427, 9.18951, 1_371_498)
LISSONE = (3175053, "Lissone", None, "IT", 45.6167, 9.2333, 45_000)
SICILY_AND_LOMBARDY = (PALERMO, CIACULLI, CINISI, MENFI, AGRIGENTO, MILANO, LISSONE)


def add_geo_cities(session: Session, rows=SICILY_AND_LOMBARDY) -> None:
    session.add_all(
        GeoCity(
            geoname_id=gid,
            name=name,
            name_it=name_it,
            country_code=cc,
            lat=lat,
            lng=lng,
            population=population,
        )
        for gid, name, name_it, cc, lat, lng, population in rows
    )
    session.flush()
