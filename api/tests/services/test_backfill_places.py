import datetime as dt
import logging
from types import SimpleNamespace

import pytest
from sqlalchemy import select, text

from app.models import PoopEntry, UserAchievement, UserSeasonStats
from app.services.recompute import lock_user_for_write, recompute_user_season
from app.services.season_catalog import ensure_season_catalog
from app.services.seasons import season_by_year
from scripts import backfill_places as cli
from scripts.backfill_places import backfill_places
from tests.services.places_support import (
    COMO,
    MILANO,
    PARIGI,
    ROMA,
    add_cities,
    add_entry,
    add_user,
)

STAMP = dt.datetime(2027, 6, 1, 8, 0, tzinfo=dt.UTC)
SEA = (43.2, 8.0)


def day(n: int, year: int = 2027) -> dt.datetime:
    return dt.datetime(year, 5, 1, 9, 0, tzinfo=dt.UTC) + dt.timedelta(days=n)


def places(session) -> dict[int, tuple]:
    session.expire_all()
    return {
        e.id: (e.city_id, e.country_code, e.geo_resolved_at)
        for e in session.scalars(select(PoopEntry).order_by(PoopEntry.id))
    }


@pytest.fixture
def bind(svc_session):
    return svc_session.get_bind()


@pytest.fixture
def seeded(svc_session):
    add_cities(svc_session)
    user = add_user(svc_session)
    rows = {
        "milan": add_entry(svc_session, user, day(0), lat=45.4642, lng=9.19),
        "como": add_entry(svc_session, user, day(1), lat=45.81, lng=9.08),
        "paris": add_entry(svc_session, user, day(2), lat=48.85, lng=2.35),
        "rome26": add_entry(svc_session, user, day(3, 2026), lat=41.9, lng=12.5, year=2026),
        "sea": add_entry(svc_session, user, day(4), lat=SEA[0], lng=SEA[1]),
        "nopos": add_entry(svc_session, user, day(5)),
    }
    return user, rows


def test_fills_the_place_of_every_season_and_leaves_the_rest(svc_session, bind, seeded):
    _, rows = seeded

    result = backfill_places(bind, now=STAMP)

    got = places(svc_session)
    assert got[rows["milan"].id] == (MILANO[0], "IT", STAMP)
    assert got[rows["como"].id] == (COMO[0], "IT", STAMP)
    assert got[rows["paris"].id] == (PARIGI[0], "FR", STAMP)
    assert got[rows["rome26"].id] == (ROMA[0], "IT", STAMP)
    assert got[rows["sea"].id] == (None, None, None)
    assert got[rows["nopos"].id] == (None, None, None)
    assert (result.scanned, result.resolved, result.unmatched) == (5, 4, 1)


def test_works_in_batches(svc_session, bind, seeded):
    result = backfill_places(bind, batch_size=2, now=STAMP)

    assert (result.batches, result.scanned, result.resolved) == (3, 5, 4)


def test_the_batch_size_is_validated(bind):
    with pytest.raises(ValueError):
        backfill_places(bind, batch_size=0)


def test_dry_run_counts_but_writes_nothing(svc_session, bind, seeded):
    before = places(svc_session)

    result = backfill_places(bind, dry_run=True, now=STAMP)

    assert (result.scanned, result.resolved) == (5, 4)
    assert places(svc_session) == before


def test_a_second_run_changes_nothing_and_keeps_the_first_timestamp(svc_session, bind, seeded):
    backfill_places(bind, now=STAMP)
    first = places(svc_session)

    again = backfill_places(bind, batch_size=2, now=STAMP + dt.timedelta(days=1))

    assert places(svc_session) == first
    assert (again.scanned, again.resolved) == (1, 0)


def test_entries_already_resolved_are_not_touched(svc_session, bind, seeded):
    _, rows = seeded
    rows["milan"].geo_resolved_at = day(-30)
    rows["milan"].country_code = "XX"
    svc_session.flush()

    backfill_places(bind, now=STAMP)

    assert places(svc_session)[rows["milan"].id] == (None, "XX", day(-30))


def test_an_empty_geo_city_is_reported_and_nothing_is_written(svc_session, bind):
    user = add_user(svc_session)
    add_entry(svc_session, user, day(0), lat=45.46, lng=9.19)

    result = backfill_places(bind, now=STAMP)

    assert result.geo_city_empty and result.scanned == 0
    assert all(p == (None, None, None) for p in places(svc_session).values())


def test_stats_xp_and_unlocks_do_not_change(svc_session, bind, seeded):
    user, rows = seeded
    for year in (2026, 2027):
        season = season_by_year(svc_session, year)
        ensure_season_catalog(svc_session, season)
        lock_user_for_write(svc_session, user.id)
        recompute_user_season(svc_session, user.id, season, dt.datetime(year, 12, 1, tzinfo=dt.UTC))

    def frozen():
        svc_session.expire_all()
        stats = [
            (s.season_id, s.total, s.xp, s.weight_g, s.streak_cur, s.streak_max, s.counts)
            for s in svc_session.scalars(
                select(UserSeasonStats).order_by(UserSeasonStats.season_id)
            )
        ]
        unlocks = sorted(
            (u.season_id, u.code, u.unlocked_at, u.source)
            for u in svc_session.scalars(select(UserAchievement))
        )
        entries = [
            (e.id, e.xp_awarded, e.weight_g, e.occurred_at, e.lat, e.lng)
            for e in svc_session.scalars(select(PoopEntry).order_by(PoopEntry.id))
        ]
        return stats, unlocks, entries

    before = frozen()
    assert before[0] and before[1]

    backfill_places(bind, now=STAMP)

    assert frozen() == before
    assert places(svc_session)[rows["rome26"].id][0] == ROMA[0]


def test_no_recompute_is_triggered(svc_session, bind, seeded, monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("the backfill must not recompute")

    monkeypatch.setattr("app.services.recompute.recompute_user_season", boom)
    monkeypatch.setattr("app.services.recompute.apply_recompute", boom)

    assert backfill_places(bind, now=STAMP).resolved == 4


def test_each_batch_takes_the_shared_write_lock(svc_session, bind, seeded, monkeypatch):
    taken = []
    real = cli.lock_shared_for_app_write
    monkeypatch.setattr(cli, "lock_shared_for_app_write", lambda s: (taken.append(1), real(s)))

    backfill_places(bind, batch_size=2, now=STAMP)

    assert len(taken) == 4  # three batches and the final empty read


def test_a_late_resolution_by_another_writer_is_not_overwritten(svc_session, bind, seeded):
    _, rows = seeded
    rows["milan"].lat, rows["milan"].lng = 41.9, 12.5
    svc_session.flush()
    svc_session.execute(
        text("UPDATE poop_entry SET geo_resolved_at = :t, country_code = 'ZZ' WHERE id = :id"),
        {"t": day(-1), "id": rows["milan"].id},
    )

    backfill_places(bind, now=STAMP)

    assert places(svc_session)[rows["milan"].id][1:] == ("ZZ", day(-1))


def test_reresolve_rewrites_stale_places_and_clears_the_unmatched(svc_session, bind, seeded):
    _, rows = seeded
    backfill_places(bind, now=STAMP)
    svc_session.execute(
        text(
            "UPDATE poop_entry SET city_id = :city, country_code = 'FR', geo_resolved_at = :t"
            " WHERE id IN (:milan, :sea)"
        ),
        {"city": PARIGI[0], "t": day(-1), "milan": rows["milan"].id, "sea": rows["sea"].id},
    )
    later = STAMP + dt.timedelta(days=1)

    result = backfill_places(bind, reresolve=True, batch_size=2, now=later)

    got = places(svc_session)
    assert (result.scanned, result.resolved) == (5, 4)
    assert got[rows["milan"].id] == (MILANO[0], "IT", later)
    assert got[rows["como"].id] == (COMO[0], "IT", later)
    assert got[rows["sea"].id] == (None, None, None)
    assert got[rows["nopos"].id] == (None, None, None)


def test_reresolve_dry_run_writes_nothing(svc_session, bind, seeded):
    backfill_places(bind, now=STAMP)
    before = places(svc_session)
    backfill_places(bind, reresolve=True, dry_run=True, now=STAMP + dt.timedelta(days=1))
    assert places(svc_session) == before


def test_reresolve_keeps_stats_xp_and_unlocks(svc_session, bind, seeded, monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("the backfill must not recompute")

    monkeypatch.setattr("app.services.recompute.recompute_user_season", boom)
    monkeypatch.setattr("app.services.recompute.apply_recompute", boom)
    before = [
        (e.id, e.xp_awarded, e.weight_g, e.occurred_at)
        for e in svc_session.scalars(select(PoopEntry).order_by(PoopEntry.id))
    ]

    backfill_places(bind, reresolve=True, now=STAMP)

    svc_session.expire_all()
    assert [
        (e.id, e.xp_awarded, e.weight_g, e.occurred_at)
        for e in svc_session.scalars(select(PoopEntry).order_by(PoopEntry.id))
    ] == before


def test_coordinates_are_never_logged(svc_session, bind, seeded, caplog):
    with caplog.at_level(logging.DEBUG, logger="app"), caplog.at_level(
        logging.DEBUG, logger="scripts"
    ):
        backfill_places(bind, now=STAMP)
    logged = " ".join(r.getMessage() for r in caplog.records)
    for needle in ("45.4642", "9.19", "48.85", "2.35"):
        assert needle not in logged


class _Engine:
    def dispose(self) -> None:
        pass


@pytest.fixture
def cli_env(bind, monkeypatch):
    real = cli.backfill_places
    monkeypatch.setattr(cli, "get_settings", lambda: SimpleNamespace(DATABASE_URL="unused"))
    monkeypatch.setattr(cli, "make_engine", lambda url: _Engine())
    monkeypatch.setattr(cli, "backfill_places", lambda engine, **kw: real(bind, **kw))


def test_cli_prints_a_summary_without_coordinates(svc_session, seeded, cli_env, capsys):

    assert cli.main(["--dry-run", "--batch-size", "2"]) == 0

    out = capsys.readouterr().out
    assert "would resolve 4" in out and "3 batches" in out
    assert "45.46" not in out and "48.85" not in out


def test_cli_exits_2_when_geo_city_is_empty(svc_session, cli_env, capsys):

    assert cli.main([]) == 2
    assert "geo_city is empty" in capsys.readouterr().out
