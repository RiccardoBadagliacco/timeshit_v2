import datetime as dt
import logging

import pytest
from sqlalchemy import event, text

from app.models import GeoCity, PoopEntry
from app.schemas.entries import EntryCreate
from app.services import entries as svc
from app.services.places import nearest_place, resolve_place
from tests.api.test_me_query_plans import _explain, _indexes_used, _seqscan_off
from tests.services.places_support import (
    COMO,
    MENTON,
    MILANO,
    ROMA,
    VENTIMIGLIA,
    WHEN,
    add_cities,
    add_user,
)

NORTHERN = (7001, "Hammerfest-ish", None, "NO", 60.0, 10.486)


def unplaced(lat=None, lng=None) -> PoopEntry:
    return PoopEntry(lat=lat, lng=lng)


def place_of(entry: PoopEntry):
    return (entry.city_id, entry.country_code, entry.geo_resolved_at)


@pytest.fixture
def cities(svc_session):
    add_cities(svc_session)
    return svc_session


def test_milan_coordinates_resolve_to_milano_italy(cities):
    entry = unplaced(45.4642, 9.19)
    resolve_place(cities, entry, WHEN)
    assert place_of(entry) == (MILANO[0], "IT", WHEN)


def test_without_a_clock_the_resolution_time_is_now(cities):
    entry = unplaced(45.4642, 9.19)
    resolve_place(cities, entry)
    assert entry.geo_resolved_at is not None
    assert abs(dt.datetime.now(dt.UTC) - entry.geo_resolved_at) < dt.timedelta(minutes=1)


def test_the_closest_city_wins_when_two_are_in_range(cities):
    entry = unplaced(45.65, 9.12)
    resolve_place(cities, entry, WHEN)
    assert entry.city_id == COMO[0]


def test_a_point_at_sea_beyond_30_km_stays_unresolved(cities):
    entry = unplaced(43.2, 8.0)
    resolve_place(cities, entry, WHEN)
    assert place_of(entry) == (None, None, None)


def test_inside_the_box_but_past_30_km_is_rejected(cities):
    far = unplaced(ROMA[4] + 0.29, ROMA[5])
    near = unplaced(ROMA[4] + 0.26, ROMA[5])
    resolve_place(cities, far, WHEN)
    resolve_place(cities, near, WHEN)
    assert far.city_id is None
    assert near.city_id == ROMA[0]


def test_the_longitude_box_widens_with_the_latitude(svc_session):
    add_cities(svc_session, (NORTHERN,))
    entry = unplaced(60.0, 10.0)
    resolve_place(svc_session, entry, WHEN)
    assert entry.city_id == NORTHERN[0]


def test_border_case_resolves_to_the_nearest_city_even_across_the_border(cities):
    italian_side = nearest_place(cities, 43.80, 7.58)
    french_side = nearest_place(cities, 43.78, 7.52)
    assert (italian_side.city_id, italian_side.country_code) == (VENTIMIGLIA[0], "IT")
    assert (french_side.city_id, french_side.country_code) == (MENTON[0], "FR")


def test_no_coordinates_is_a_no_op_and_runs_no_query(cities):
    statements = []
    event.listen(
        cities.get_bind(), "before_cursor_execute", lambda *a, **k: statements.append(a[2])
    )
    for entry in (unplaced(), unplaced(lat=45.46), unplaced(lng=9.19)):
        resolve_place(cities, entry, WHEN)
        assert place_of(entry) == (None, None, None)
    assert statements == []


def test_an_empty_geo_city_leaves_the_entry_unresolved(svc_session):
    entry = unplaced(45.4642, 9.19)
    resolve_place(svc_session, entry, WHEN)
    assert place_of(entry) == (None, None, None)


@pytest.mark.parametrize("lat", [90.5, -91.0])
def test_impossible_coordinates_are_ignored(cities, lat):
    assert nearest_place(cities, lat, 9.0) is None


def test_the_lookup_is_one_query_on_the_lat_lng_index(cities):
    cities.execute(text("ANALYZE geo_city"))
    seen: list[tuple[str, dict]] = []

    def record(conn, cursor, statement, parameters, context, executemany):
        seen.append((statement, dict(parameters or {})))

    event.listen(cities.get_bind(), "before_cursor_execute", record)
    resolve_place(cities, unplaced(45.4642, 9.19), WHEN)
    event.remove(cities.get_bind(), "before_cursor_execute", record)

    [(statement, params)] = [s for s in seen if "geo_city" in s[0]]
    with _seqscan_off(cities):
        assert "ix_geo_city_lat_lng" in _indexes_used(_explain(cities, statement, params))


def test_the_planner_picks_the_index_on_a_realistic_table(cities):
    cities.execute(
        text(
            "INSERT INTO geo_city (geoname_id, name, country_code, lat, lng, population) "
            "SELECT 1000000 + g, 'c' || g, 'XX', -60 + (g % 1200) / 10.0 + (g % 7) / 100.0, "
            "-179 + (g * 37 % 3580) / 10.0, 5000 FROM generate_series(1, 60000) g"
        )
    )
    cities.execute(text("ANALYZE geo_city"))
    seen: list[tuple[str, dict]] = []

    def record(conn, cursor, statement, parameters, context, executemany):
        seen.append((statement, dict(parameters or {})))

    event.listen(cities.get_bind(), "before_cursor_execute", record)
    nearest_place(cities, 45.4642, 9.19)
    event.remove(cities.get_bind(), "before_cursor_execute", record)

    [(statement, params)] = [s for s in seen if "geo_city" in s[0]]
    nodes = _explain(cities, statement, params)
    assert "ix_geo_city_lat_lng" in _indexes_used(nodes)
    assert not [n for n in nodes if n["Node Type"] == "Seq Scan"]


def test_create_entry_sets_the_place(svc_session):
    add_cities(svc_session)
    user = add_user(svc_session)
    body = EntryCreate(consistency="normale", size="media", location="casa", lat=45.46, lng=9.19)

    created = svc.create_entry(svc_session, user.id, body, WHEN)

    svc_session.expire_all()
    entry = svc_session.get(PoopEntry, created.entry.id)
    assert (entry.city_id, entry.country_code) == (MILANO[0], "IT")
    assert entry.geo_resolved_at is not None
    assert svc_session.get(GeoCity, entry.city_id).name_it == "Milano"


def test_create_entry_without_a_position_has_no_place(svc_session):
    add_cities(svc_session)
    user = add_user(svc_session)
    body = EntryCreate(consistency="normale", size="media", location="casa")

    entry = svc.create_entry(svc_session, user.id, body, WHEN).entry

    assert place_of(entry) == (None, None, None)


def test_create_entry_with_an_empty_geo_city_still_saves(svc_session):
    user = add_user(svc_session)
    body = EntryCreate(consistency="normale", size="media", location="casa", lat=45.46, lng=9.19)

    entry = svc.create_entry(svc_session, user.id, body, WHEN).entry

    assert entry.id is not None
    assert place_of(entry) == (None, None, None)


def test_coordinates_are_never_logged(svc_session, caplog):
    add_cities(svc_session)
    user = add_user(svc_session)
    body = EntryCreate(
        consistency="normale", size="media", location="casa", lat=45.123456, lng=9.654321
    )
    with caplog.at_level(logging.DEBUG, logger="app"):
        svc.create_entry(svc_session, user.id, body, WHEN)
        resolve_place(svc_session, unplaced(45.123456, 9.654321), WHEN)
    logged = " ".join(r.getMessage() for r in caplog.records)
    assert "45.123456" not in logged and "9.654321" not in logged

