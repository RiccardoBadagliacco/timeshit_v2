import datetime as dt

import pytest
from sqlalchemy import Engine, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.models import AppUser, PoopEntry
from app.settings import get_settings
from scripts import port_legacy as cli


@pytest.fixture
def env(monkeypatch, legacy_engine: Engine):
    def use(target: Engine) -> None:
        monkeypatch.setenv("DATABASE_URL", target.url.render_as_string(hide_password=False))
        monkeypatch.setenv(
            "SOURCE_DATABASE_URL", legacy_engine.url.render_as_string(hide_password=False)
        )
        get_settings.cache_clear()

    yield use
    get_settings.cache_clear()


def test_cli_refuses_unmigrated_target(env, legacy, legacy_engine, capsys):
    env(legacy_engine)
    assert cli.main([]) == 2
    assert "alembic upgrade head" in capsys.readouterr().err


def test_cli_dry_run_rolls_back(env, legacy, v3_engine, capsys):
    uid = legacy.user(1001, username="do-not-print")
    legacy.entry(uid, dt.datetime(2026, 3, 1, 9), note="secret note")
    env(v3_engine)

    assert cli.main(["--dry-run"]) == 0

    out = capsys.readouterr().out
    assert "DRY RUN" in out and "poop_entry" in out
    assert "do-not-print" not in out and "secret note" not in out
    with Session(v3_engine) as s:
        assert s.scalar(select(func.count()).select_from(PoopEntry)) == 0


def test_cli_database_error_prints_no_row_values(env, legacy, v3_engine, capsys):
    legacy.user(424242, username="do-not-print", first_name="Mario")
    legacy.user(424242, username="do-not-print-either")
    env(v3_engine)

    assert cli.main([]) == 2

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("database error, nothing committed: IntegrityError")
    assert "table=app_user" in captured.err and "constraint=uq_app_user_telegram_id" in captured.err
    everything = captured.out + captured.err
    for leaked in (
        "424242",
        "do-not-print",
        "Mario",
        "DETAIL",
        "INSERT",
        "Traceback",
        "parameters",
    ):
        assert leaked not in everything
    with Session(v3_engine) as s:
        assert s.scalar(select(func.count()).select_from(AppUser)) == 0


def test_cli_backfills_places_after_the_commit(env, legacy, v3_engine, monkeypatch, capsys):
    calls = []

    def fake(engine, **kwargs):
        calls.append((engine.url.database, kwargs))
        return cli.BackfillResult(scanned=3, resolved=2, batches=1)

    monkeypatch.setattr(cli, "backfill_places", fake)
    env(v3_engine)

    assert cli.main([]) == 0

    assert calls == [(v3_engine.url.database, {})]
    out = capsys.readouterr().out
    assert out.index("COMMITTED") < out.index("places: 3 entries")


def test_cli_dry_run_does_not_backfill_places(env, legacy, v3_engine, monkeypatch):
    monkeypatch.setattr(cli, "backfill_places", lambda *a, **k: pytest.fail("must not run"))
    env(v3_engine)

    assert cli.main(["--dry-run"]) == 0


def test_cli_reports_a_failed_backfill_without_hiding_the_committed_port(
    env, legacy, v3_engine, monkeypatch, capsys
):
    def boom(engine, **kwargs):
        raise OperationalError("SELECT 1", {"lat": 45.4642}, Exception("connection lost"))

    monkeypatch.setattr(cli, "backfill_places", boom)
    env(v3_engine)

    assert cli.main([]) == 2

    captured = capsys.readouterr()
    assert "COMMITTED" in captured.out
    assert "porting committed, places backfill failed" in captured.err
    assert "45.4642" not in captured.out + captured.err
