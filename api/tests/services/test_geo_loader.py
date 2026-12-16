import datetime as dt
import gzip
from pathlib import Path

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import OperationalError

from app.models import GeoCity, PoopEntry
from app.services.places import resolve_place
from scripts.load_geo_cities import COLUMNS, DEFAULT_FILE, load_geo_cities, read_rows
from tests.services.places_support import WHEN, add_entry, add_user

HEADER = "\t".join(COLUMNS)
ROWS = [
    "3173435\tMilan\tMilano\tIT\t45.46427\t9.18951\t1371498",
    "3178229\tComo\t\tIT\t45.80819\t9.08320\t84808",
    "2988507\tParis\tParigi\tFR\t48.85341\t2.34880\t2138551",
]


def write(path: Path, rows: list[str], header: str = HEADER) -> Path:
    with gzip.open(path, "wt", encoding="utf-8", newline="") as fh:
        fh.write("\n".join([header, *rows]) + "\n")
    return path


def snapshot(session) -> list[tuple]:
    return [
        tuple(r)
        for r in session.execute(select(*GeoCity.__table__.c).order_by(GeoCity.geoname_id))
    ]


def test_first_load_inserts_every_row_and_maps_an_empty_italian_name_to_null(svc_session, tmp_path):
    path = write(tmp_path / "c.tsv.gz", ROWS)

    result = load_geo_cities(svc_session, path)

    assert (result.rows, result.inserted, result.updated, result.unchanged) == (3, 3, 0, 0)
    milan = svc_session.get(GeoCity, 3173435)
    assert (milan.name, milan.name_it, milan.country_code) == ("Milan", "Milano", "IT")
    assert (milan.lat, milan.lng, milan.population) == (45.46427, 9.18951, 1371498)
    assert svc_session.get(GeoCity, 3178229).name_it is None


def test_the_load_is_idempotent(svc_session, tmp_path):
    path = write(tmp_path / "c.tsv.gz", ROWS)
    load_geo_cities(svc_session, path)
    first = snapshot(svc_session)

    again = load_geo_cities(svc_session, path)

    assert (again.rows, again.inserted, again.updated, again.unchanged) == (3, 0, 0, 3)
    assert snapshot(svc_session) == first


def test_a_changed_file_updates_what_differs_and_prunes_what_it_dropped(svc_session, tmp_path):
    load_geo_cities(svc_session, write(tmp_path / "a.tsv.gz", ROWS))
    changed = [
        "3173435\tMilan\tMilano\tIT\t45.46427\t9.18951\t1400000",
        ROWS[1],
        "5128581\tNew York City\tNew York\tUS\t40.71427\t-74.00597\t8175133",
    ]

    result = load_geo_cities(svc_session, write(tmp_path / "b.tsv.gz", changed))

    assert (result.inserted, result.updated, result.unchanged) == (1, 1, 1)
    assert svc_session.get(GeoCity, 3173435).population == 1400000
    assert svc_session.get(GeoCity, 2988507) is None
    assert result.pruned == 1
    assert svc_session.scalar(select(func.count()).select_from(GeoCity)) == 3


def test_a_reload_keeps_the_city_of_entries_whose_city_is_still_listed(svc_session, tmp_path):
    user = add_user(svc_session)
    load_geo_cities(svc_session, write(tmp_path / "a.tsv.gz", ROWS))
    milan = add_entry(svc_session, user, WHEN, lat=45.46, lng=9.19)
    paris = add_entry(svc_session, user, WHEN + dt.timedelta(days=1), lat=48.85, lng=2.35)
    resolve_place(svc_session, milan, WHEN)
    resolve_place(svc_session, paris, WHEN)
    svc_session.flush()
    shrunk = [
        "3173435\tMilan\tMilano\tIT\t45.46427\t9.18951\t1500000",
        "5128581\tNew York City\tNew York\tUS\t40.71427\t-74.00597\t8175133",
    ]

    result = load_geo_cities(svc_session, write(tmp_path / "b.tsv.gz", shrunk))
    svc_session.expire_all()

    assert (result.pruned, result.entries_reset) == (2, 1)
    assert (milan.city_id, milan.country_code, milan.geo_resolved_at) == (3173435, "IT", WHEN)
    assert (paris.city_id, paris.country_code, paris.geo_resolved_at) == (None, None, None)
    assert svc_session.get(GeoCity, 2988507) is None
    assert svc_session.get(GeoCity, 3178229) is None


def test_an_unchanged_reload_prunes_nothing(svc_session, tmp_path):
    path = write(tmp_path / "a.tsv.gz", ROWS)
    load_geo_cities(svc_session, path)
    result = load_geo_cities(svc_session, path)
    assert (result.pruned, result.entries_reset) == (0, 0)


def test_an_empty_file_is_refused_and_prunes_nothing(svc_session, tmp_path):
    load_geo_cities(svc_session, write(tmp_path / "a.tsv.gz", ROWS))
    with pytest.raises(ValueError, match="no rows"):
        load_geo_cities(svc_session, write(tmp_path / "b.tsv.gz", []))
    assert svc_session.scalar(select(func.count()).select_from(GeoCity)) == 3


def test_the_staging_table_does_not_survive_the_load(svc_session, tmp_path):
    path = write(tmp_path / "c.tsv.gz", ROWS)
    load_geo_cities(svc_session, path)
    load_geo_cities(svc_session, path)
    assert svc_session.connection().exec_driver_sql(
        "SELECT to_regclass('pg_temp.geo_city_stage')"
    ).scalar() is None


@pytest.mark.parametrize(
    ("rows", "header", "message"),
    [
        (ROWS, "id\tname", "unexpected header"),
        (["1\tOnly\tIT"], HEADER, "expected 7 columns"),
    ],
)
def test_a_wrong_header_or_a_short_row_is_refused(svc_session, tmp_path, rows, header, message):
    path = write(tmp_path / "bad.tsv.gz", rows, header=header)
    with pytest.raises(ValueError, match=message):
        load_geo_cities(svc_session, path)


def test_the_committed_dataset_is_well_formed():
    assert DEFAULT_FILE.stat().st_size <= 8 * 1024 * 1024
    ids: set[int] = set()
    by_id = {}
    for gid, name, name_it, country, lat, lng, population in read_rows(DEFAULT_FILE):
        assert gid not in ids
        ids.add(gid)
        assert name and len(country) == 2 and country.isupper()
        assert -90 <= lat <= 90 and -180 <= lng <= 180 and population >= 0
        assert name_it != name
        by_id[gid] = (name, name_it, country)
    assert len(ids) > 150_000
    assert by_id[3173435] == ("Milan", "Milano", "IT")
    assert by_id[2643743] == ("London", "Londra", "GB")


BLOCKERS = """
SELECT a.pid, a.state, a.xact_start, left(a.query, 200) AS query,
       l.locktype, l.relation::regclass AS relation, l.mode, l.granted
FROM pg_stat_activity a JOIN pg_locks l ON l.pid = a.pid
WHERE a.datname = current_database() AND a.pid <> pg_backend_pid()
ORDER BY a.pid
"""


def load_or_explain_the_wait(session):
    # The api job used to hang here on CI only: fail fast and say who holds the lock.
    session.execute(text("SET LOCAL lock_timeout = '30s'"))
    session.execute(text("SET LOCAL statement_timeout = '90s'"))
    preexisting = session.scalar(select(func.count()).select_from(GeoCity))
    try:
        return load_geo_cities(session)
    except OperationalError as exc:
        with session.get_bind().engine.connect() as probe:
            rows = probe.execute(text(BLOCKERS)).all()
        pytest.fail(f"{exc.orig!r}; geo_city had {preexisting} rows before; other sessions: {rows}")


def test_the_real_dataset_loads_idempotently_and_resolves_milan(svc_session):
    first = load_or_explain_the_wait(svc_session)
    again = load_or_explain_the_wait(svc_session)

    assert first.inserted == first.rows > 150_000
    assert (again.inserted, again.updated, again.unchanged) == (0, 0, first.rows)
    entry = PoopEntry(lat=45.4642, lng=9.19)
    resolve_place(svc_session, entry, WHEN)
    assert (entry.city_id, entry.country_code) == (3173435, "IT")
    assert svc_session.get(GeoCity, entry.city_id).name_it == "Milano"
    sea = PoopEntry(lat=43.2, lng=8.0)
    resolve_place(svc_session, sea, WHEN)
    assert sea.city_id is None
