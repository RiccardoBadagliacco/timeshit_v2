import csv
import datetime as dt
from pathlib import Path

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.porting import port_legacy
from app.porting.reconcile import Check, reconcile
from app.settings import get_settings
from scripts import reconcile as cli

NOW = dt.datetime(2026, 12, 14, 12, 0, tzinfo=dt.UTC)
YEAR = 2026
SECRETS = ("do-not-print", "secret note", "9.1234", "777777")


def at(m: int, d: int, h: int = 7, mi: int = 0, y: int = YEAR) -> dt.datetime:
    return dt.datetime(y, m, d, h, mi)


def populate(legacy) -> dict[str, int]:
    u1 = legacy.user(777777, username="do-not-print")
    u2 = legacy.user(1002)
    u3 = legacy.user(1003)
    ids = {"u1": u1, "u2": u2, "u3": u3}
    for day in range(1, 6):
        ids[f"u1_d{day}"] = legacy.entry(
            u1, at(1, day), consistency="normal", size="M", location="work", note="secret note"
        )
    ids["pellets"] = legacy.entry(
        u1, at(2, 1), consistency="pellets", size="XL", location="wild", lat=45.0, lng=9.1234
    )
    ids["home"] = legacy.entry(
        u1, at(2, 2), consistency="hard", size="S", location="home", lat=9.1234, lng=9.1234
    )
    ids["soft"] = legacy.entry(u1, at(2, 3), consistency="soft", size="L", location="friend")
    # 00:30 Rome on Jan 1 2026 (UTC year 2025): the Rome season owns it, the UTC bucket does not.
    ids["boundary_in"] = legacy.entry(u2, at(12, 31, 23, 30, YEAR - 1), size="XL", xp_awarded=70)
    ids["u2_a"] = legacy.entry(u2, at(3, 10), consistency="liq", location="public", xp_awarded=30)
    ids["u2_b"] = legacy.entry(u2, at(3, 11), consistency="morbida", location="travel")
    # 00:30 Rome on Jan 1 2027: belongs to the next season.
    ids["next_season"] = legacy.entry(u2, at(12, 31, 23, 30))
    legacy.unlock(u1, "first", at(1, 1))
    legacy.unlock(u2, "first", at(12, 31, 23, 30, YEAR - 1))
    legacy.unlock(u1, "not_a_real_code", at(1, 2))
    legacy.execute(
        "ALTER TABLE userstats ADD COLUMN IF NOT EXISTS xp_total INTEGER,"
        " ADD COLUMN IF NOT EXISTS total_poops INTEGER"
    )
    legacy.execute(
        "INSERT INTO userstats (user_id, xp_total, total_poops)"
        " SELECT user_id, sum(xp_awarded), count(*) FROM poopentry GROUP BY user_id"
    )
    return ids


@pytest.fixture
def ported(legacy, legacy_engine: Engine, v3_engine: Engine):
    ids = populate(legacy)
    with Session(v3_engine) as session:
        port_legacy(legacy_engine, session, now=NOW)
        session.commit()
    yield ids
    with v3_engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE user_achievement, user_season_stats, poop_entry, achievement_def,"
                " app_user RESTART IDENTITY CASCADE"
            )
        )
        conn.execute(text("UPDATE season SET config = '{}'::jsonb"))


@pytest.fixture
def env(monkeypatch, legacy_engine: Engine, v3_engine: Engine):
    monkeypatch.setenv("DATABASE_URL", v3_engine.url.render_as_string(hide_password=False))
    monkeypatch.setenv(
        "SOURCE_DATABASE_URL", legacy_engine.url.render_as_string(hide_password=False)
    )
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def run(legacy_engine: Engine, v3_engine: Engine) -> list[Check]:
    return reconcile(legacy_engine, v3_engine, YEAR)


def blocking_bad(checks: list[Check]) -> set[tuple[str, int | None]]:
    return {(c.name, c.legacy_id) for c in checks if c.severity == "blocking" and not c.ok}


def named(checks: list[Check], name: str, legacy_id: int | None = None) -> Check:
    return next(c for c in checks if c.name == name and c.legacy_id == legacy_id)


def v3(v3_engine: Engine, sql: str, **params) -> None:
    with v3_engine.begin() as conn:
        conn.execute(text(sql), params)


def test_all_ok(ported, legacy_engine, v3_engine):
    checks = run(legacy_engine, v3_engine)

    assert blocking_bad(checks) == set()
    u1, u2 = ported["u1"], ported["u2"]
    assert named(checks, "entries_count", u1).expected == 8
    assert named(checks, "entries_count", u2).expected == 3
    assert named(checks, "entries_total").actual == 11
    assert named(checks, "active_users").actual == 2
    assert named(checks, "users_ported").actual == 3
    assert named(checks, "legacy_unlocks", u1).actual == 1
    assert named(checks, "stats_total", u1).actual == 8
    # pellets maps to dura + palline; the home entry loses its coordinates
    assert named(checks, "consistency_counts", u1).actual == {"dura": 2, "normale": 6}
    assert named(checks, "shape_counts", u1).actual == {"none": 7, "palline": 1}
    assert named(checks, "coords_count", u1).expected == 1
    assert named(checks, "location_counts", u1).actual["natura"] == 1
    assert named(checks, "weight_g", u2).actual == 350 + 180 + 180


def test_info_checks(ported, legacy_engine, v3_engine):
    checks = run(legacy_engine, v3_engine)

    assert named(checks, "legacy_entries_other_years").actual == 1
    unknown = named(checks, "legacy_unlocks_not_in_catalog")
    assert (unknown.actual, unknown.detail) == (1, "not_a_real_code=1")
    assert named(checks, "engine_only_unlocks").actual > 0
    # Rome-year season keeps the XL 00:30 entry (+350) and drops the next-year M one (-180)
    utc = named(checks, "weight_g_total_legacy_utc_year")
    assert not utc.ok and utc.actual - utc.expected == 350 - 180
    assert named(checks, "hour_histogram_utc").ok
    rome = named(checks, "hour_histogram_rome")
    assert rome.ok and sum(rome.actual) == 11
    assert named(checks, "peak_hour_rome").ok
    assert all(c.ok for c in checks if c.name.startswith("userstats_"))


def test_userstats_difference_is_info_only(ported, legacy_engine, v3_engine, legacy):
    legacy.execute(
        "UPDATE userstats SET xp_total = xp_total + 5 WHERE user_id = :u", u=ported["u1"]
    )

    checks = run(legacy_engine, v3_engine)

    assert not named(checks, "userstats_xp_total_lifetime", ported["u1"]).ok
    assert blocking_bad(checks) == set()


def test_stats_streak_max_and_counts_match(ported, legacy_engine, v3_engine):
    checks = run(legacy_engine, v3_engine)

    u1, u2 = ported["u1"], ported["u2"]
    streak = named(checks, "stats_streak_max", u1)
    assert (streak.severity, streak.expected, streak.actual, streak.ok) == ("info", 5, 5, True)
    assert named(checks, "stats_streak_max", u2).actual == 2
    counts = named(checks, "stats_counts", u1)
    assert counts.severity == "info" and counts.ok
    assert counts.actual["consistency"] == {"dura": 2, "normale": 6}
    assert counts.actual["shape"] == {"palline": 1}
    assert all(c.ok for c in checks if c.name.startswith("stats_"))


def test_streak_max_counts_days_not_entries(ported, legacy, legacy_engine, v3_engine):
    legacy.entry(ported["u1"], at(1, 1, 8))
    legacy.entry(ported["u1"], at(1, 3, 8))
    with Session(v3_engine) as session:
        port_legacy(legacy_engine, session, now=NOW)
        session.commit()

    checks = run(legacy_engine, v3_engine)

    streak = named(checks, "stats_streak_max", ported["u1"])
    assert (streak.expected, streak.actual, streak.ok) == (5, 5, True)
    assert named(checks, "entries_count", ported["u1"]).actual == 10
    assert blocking_bad(checks) == set()


def test_stale_streak_and_counts_are_info_only(ported, legacy_engine, v3_engine):
    v3(v3_engine, "UPDATE user_season_stats SET streak_max = streak_max + 1, counts = '{}'::jsonb")

    checks = run(legacy_engine, v3_engine)

    for name in ("stats_streak_max", "stats_counts"):
        stale = named(checks, name, ported["u1"])
        assert stale.severity == "info" and not stale.ok
    assert blocking_bad(checks) == set()


def test_comparison_window_is_the_season_row(ported, legacy_engine, v3_engine):
    with v3_engine.connect() as conn:
        ends_at = conn.execute(text("SELECT ends_at FROM season WHERE year = 2026")).scalar_one()
    v3(
        v3_engine,
        "UPDATE season SET ends_at = :e WHERE year = 2026",
        e=dt.datetime(2026, 2, 28, 23, tzinfo=dt.UTC),
    )
    try:
        checks = run(legacy_engine, v3_engine)
    finally:
        v3(v3_engine, "UPDATE season SET ends_at = :e WHERE year = 2026", e=ends_at)

    # Rome calendar year would have counted 11 legacy entries; the shortened season keeps 9.
    assert named(checks, "entries_total").expected == 9
    assert ("season_bounds", None) in blocking_bad(checks)


def test_user_deleted_legacy_entry_is_reported(ported, legacy_engine, v3_engine):
    v3(
        v3_engine,
        "UPDATE poop_entry SET deleted_at = now(), deleted_by = 'user' WHERE legacy_id = :i",
        i=ported["u1_d2"],
    )

    checks = run(legacy_engine, v3_engine)

    assert named(checks, "v3_user_deleted_legacy_entries").actual == 1
    assert named(checks, "v3_soft_deleted_legacy_entries").actual == 0
    assert ("entries_count", ported["u1"]) in blocking_bad(checks)


def test_missing_entry(ported, legacy_engine, v3_engine):
    v3(v3_engine, "DELETE FROM poop_entry WHERE legacy_id = :i", i=ported["u1_d3"])

    bad = blocking_bad(run(legacy_engine, v3_engine))

    u1 = ported["u1"]
    assert {
        ("entries_count", u1),
        ("xp_sum", u1),
        ("weight_g", u1),
        ("entries_total", None),
        ("entry_ids", None),
        ("stats_total", u1),
    } <= bad
    assert not any(uid == ported["u2"] for _, uid in bad)


def test_altered_xp(ported, legacy_engine, v3_engine):
    v3(
        v3_engine,
        "UPDATE poop_entry SET xp_awarded = xp_awarded + 1 WHERE legacy_id = :i",
        i=ported["u2_a"],
    )

    checks = run(legacy_engine, v3_engine)

    u2 = ported["u2"]
    assert {("xp_sum", u2), ("xp_total", None), ("stats_xp", u2)} <= blocking_bad(checks)
    xp = named(checks, "xp_sum", u2)
    assert xp.actual - xp.expected == 1
    assert ("entries_count", u2) not in blocking_bad(checks)


def test_altered_timestamp(ported, legacy_engine, v3_engine):
    v3(
        v3_engine,
        "UPDATE poop_entry SET occurred_at = occurred_at + interval '1 hour' WHERE legacy_id = :i",
        i=ported["u1_d3"],
    )

    bad = blocking_bad(run(legacy_engine, v3_engine))

    assert ("occurred_at_checksum", ported["u1"]) in bad


def test_missing_legacy_unlock(ported, legacy_engine, v3_engine):
    v3(
        v3_engine,
        "DELETE FROM user_achievement WHERE source = 'legacy' AND code = 'first'"
        " AND user_id = (SELECT id FROM app_user WHERE legacy_id = :u)",
        u=ported["u1"],
    )

    checks = run(legacy_engine, v3_engine)

    assert blocking_bad(checks) == {("legacy_unlocks", ported["u1"])}
    assert "missing=['first']" in named(checks, "legacy_unlocks", ported["u1"]).detail


def test_changed_legacy_unlock_time(ported, legacy_engine, v3_engine):
    v3(
        v3_engine,
        "UPDATE user_achievement SET unlocked_at = unlocked_at + interval '1 minute'"
        " WHERE source = 'legacy' AND code = 'first'"
        " AND user_id = (SELECT id FROM app_user WHERE legacy_id = :u)",
        u=ported["u2"],
    )

    checks = run(legacy_engine, v3_engine)

    assert blocking_bad(checks) == {("legacy_unlocks", ported["u2"])}
    assert "unlocked_at_changed=['first']" in named(checks, "legacy_unlocks", ported["u2"]).detail


def test_stale_stats(ported, legacy_engine, v3_engine):
    v3(v3_engine, "UPDATE user_season_stats SET total = total + 1, weight_g = 0")

    bad = blocking_bad(run(legacy_engine, v3_engine))

    assert {("stats_total", ported["u1"]), ("stats_weight_g", ported["u2"])} <= bad
    assert not any(name == "entries_count" for name, _ in bad)


def test_home_coordinates_leak(ported, legacy_engine, v3_engine):
    v3(v3_engine, "UPDATE poop_entry SET lat = 1, lng = 1 WHERE legacy_id = :i", i=ported["home"])

    bad = blocking_bad(run(legacy_engine, v3_engine))

    assert {("home_coords_in_v3", None), ("coords_count", ported["u1"])} <= bad


def test_unknown_season_year(ported, legacy_engine, v3_engine):
    checks = reconcile(legacy_engine, v3_engine, 1999)

    assert [(c.name, c.ok) for c in checks] == [("season_exists", False)]


def test_cli_ok_writes_csv_without_personal_data(ported, env, tmp_path: Path, capsys):
    path = tmp_path / "reports" / "reconcile_2026.csv"

    assert cli.main(["--year", "2026", "--csv", str(path)]) == 0

    out = capsys.readouterr().out
    assert "blocking: OK=" in out and "MISMATCH=0" in out
    assert "entries: 11 -> 11 [OK]" in out
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    assert {"check", "severity", "status", "legacy_id", "expected", "actual"} <= rows[0].keys()
    assert any(r["check"] == "entries_total" and r["status"] == "OK" for r in rows)
    text_all = out + path.read_text(encoding="utf-8")
    assert not [s for s in SECRETS if s in text_all]


def test_cli_exit_1_on_blocking_mismatch(ported, env, v3_engine, tmp_path: Path, capsys):
    v3(v3_engine, "DELETE FROM poop_entry WHERE legacy_id = :i", i=ported["u1_d1"])
    path = tmp_path / "r.csv"

    assert cli.main(["--year", "2026", "--csv", str(path)]) == 1

    out = capsys.readouterr().out
    assert "blocking MISMATCH" in out and f"user {ported['u1']}" in out
    statuses = {(r["check"], r["status"]) for r in csv.DictReader(path.open(encoding="utf-8"))}
    assert ("entries_count", "MISMATCH") in statuses


def test_cli_requires_source_url(env, monkeypatch, capsys):
    monkeypatch.delenv("SOURCE_DATABASE_URL")
    get_settings.cache_clear()

    assert cli.main(["--year", "2026"]) == 2
    assert "SOURCE_DATABASE_URL" in capsys.readouterr().err


def test_cli_database_error_exits_2_without_values(ported, env, v3_engine, monkeypatch, capsys):
    monkeypatch.setenv("SOURCE_DATABASE_URL", v3_engine.url.render_as_string(hide_password=False))
    get_settings.cache_clear()

    assert cli.main(["--year", "2026"]) == 2

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("database error: ProgrammingError")
    assert "Traceback" not in captured.err and "poopentry" not in captured.err


def test_cli_integrity_error_prints_only_schema_names(env, monkeypatch, capsys):
    class Diag:
        table_name = "poop_entry"
        constraint_name = "uq_poop_entry_legacy_id"

    class Orig(Exception):
        diag = Diag()

    def boom(*_args):
        raise IntegrityError(
            "INSERT INTO poop_entry (note) VALUES (%(note)s)",
            {"note": "secret note"},
            Orig("DETAIL: Key (legacy_id)=(777777) already exists."),
            hide_parameters=True,
        )

    monkeypatch.setattr(cli, "reconcile", boom)

    assert cli.main(["--year", "2026"]) == 2

    err = capsys.readouterr().err
    assert err == (
        "database error: IntegrityError table=poop_entry constraint=uq_poop_entry_legacy_id\n"
    )
