import pytest
from sqlalchemy import event, text

from app.services import metro
from app.services.metro import METRO_MIN_POPULATION, METRO_RADIUS_KM, Metro, metros_of
from tests.api.test_me_query_plans import _explain, _indexes_used, _seqscan_off
from tests.services.metro_support import (
    AGRIGENTO,
    CIACULLI,
    CINISI,
    LISSONE,
    MENFI,
    MILANO,
    PALERMO,
    add_geo_cities,
)


@pytest.fixture
def cities(svc_session):
    add_geo_cities(svc_session)
    return svc_session


def ids(*rows):
    return [row[0] for row in rows]


def test_the_rule_is_a_hundred_thousand_people_within_thirty_km():
    assert (METRO_MIN_POPULATION, METRO_RADIUS_KM) == (100_000, 30.0)


def test_suburbs_and_nearby_towns_fold_into_the_big_city(cities):
    folded = metros_of(cities, ids(PALERMO, CIACULLI, CINISI))
    assert set(folded.values()) == {Metro(PALERMO[0], "Palermo", "IT")}
    assert set(folded) == set(ids(PALERMO, CIACULLI, CINISI))


def test_a_town_far_from_any_big_city_stays_itself(cities):
    folded = metros_of(cities, ids(MENFI, AGRIGENTO))
    assert folded[MENFI[0]] == Metro(MENFI[0], "Menfi", "IT")
    assert folded[AGRIGENTO[0]] == Metro(AGRIGENTO[0], "Agrigento", "IT")


def test_the_metro_name_is_the_italian_one_when_there_is_one(cities):
    assert metros_of(cities, ids(LISSONE, MILANO)) == {
        LISSONE[0]: Metro(MILANO[0], "Milano", "IT"),
        MILANO[0]: Metro(MILANO[0], "Milano", "IT"),
    }


def test_a_big_city_next_to_a_bigger_one_stays_itself(cities):
    monza = (3173331, "Monza", None, "IT", 45.58005, 9.27289, 123_000)
    add_geo_cities(cities, (monza,))
    assert metros_of(cities, [monza[0]])[monza[0]].geoname_id == monza[0]


def test_the_radius_is_centre_to_centre_thirty_km(cities):
    near = (9001, "Near", None, "IT", MILANO[4] + 29 / 111.32, MILANO[5], 5_000)
    far = (9002, "Far", None, "IT", MILANO[4] + 31 / 111.32, MILANO[5], 5_000)
    add_geo_cities(cities, (near, far))
    folded = metros_of(cities, [9001, 9002])
    assert folded[9001].geoname_id == MILANO[0]
    assert folded[9002].geoname_id == 9002


def test_longitude_degrees_shrink_with_latitude(cities):
    tromso = (9010, "Tromso", None, "NO", 69.65, 18.96, 77_000)
    big = (9011, "Bigville", None, "NO", 69.65, 18.96 + 25 / (111.32 * 0.3512), 150_000)
    out = (9012, "Outville", None, "NO", 69.65, 18.96 + 35 / (111.32 * 0.3512), 150_000)
    add_geo_cities(cities, (tromso, big, out))
    assert metros_of(cities, [9010])[9010].geoname_id == 9011
    assert metros_of(cities, [9011])[9011].geoname_id == 9011


def test_the_most_populous_candidate_wins_then_the_lowest_id(cities):
    one = (9021, "One", None, "IT", 45.0, 9.0, 300_000)
    two = (9022, "Two", None, "IT", 45.01, 9.0, 300_000)
    three = (9023, "Three", None, "IT", 45.02, 9.0, 400_000)
    tiny = (9024, "Tiny", None, "IT", 45.015, 9.0, 1_000)
    add_geo_cities(cities, (one, two, three, tiny))
    two_small = (9025, "TwoSmall", None, "IT", 45.012, 9.0, 50_000)
    add_geo_cities(cities, (two_small,))
    assert {metros_of(cities, [t[0]])[t[0]].geoname_id for t in (tiny, two_small)} == {9023}
    big_ones = {metros_of(cities, [t[0]])[t[0]].geoname_id for t in (one, two, three)}
    assert big_ones == {9021, 9022, 9023}


def test_cities_in_another_country_across_the_border_can_fold_too(cities):
    menton = (2994135, "Menton", None, "FR", 43.77446, 7.50030, 28_000)
    nice = (2990440, "Nice", None, "FR", 43.70313, 7.26608, 338_000)
    add_geo_cities(cities, (menton, nice))
    assert metros_of(cities, [menton[0]])[menton[0]] == Metro(nice[0], "Nice", "FR")


def test_unknown_ids_are_left_out_and_nothing_is_not_a_query(cities):
    assert metros_of(cities, [123456789]) == {}
    assert metros_of(cities, []) == {}


def test_the_lookup_is_one_query_on_the_lat_lng_index(cities):
    cities.execute(text("ANALYZE geo_city"))
    seen: list[tuple[str, dict]] = []

    def record(conn, cursor, statement, parameters, context, executemany):
        seen.append((statement, dict(parameters or {})))

    event.listen(cities.get_bind(), "before_cursor_execute", record)
    metros_of(cities, ids(PALERMO, CIACULLI, CINISI))
    event.remove(cities.get_bind(), "before_cursor_execute", record)

    [(statement, params)] = [s for s in seen if "geo_city" in s[0]]
    with _seqscan_off(cities):
        assert "ix_geo_city_lat_lng" in _indexes_used(_explain(cities, statement, params))


def test_the_module_documents_where_the_constants_live():
    assert metro.__doc__ and "METRO_MIN_POPULATION" in metro.__doc__
