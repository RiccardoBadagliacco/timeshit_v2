from datetime import UTC, datetime

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text

from alembic import command
from app.models import Base

EXPECTED_TABLES = {
    "season",
    "app_user",
    "poop_entry",
    "achievement_def",
    "user_achievement",
    "user_season_stats",
    "outbox",
    "water_log",
    "geo_city",
    "reminder_pref",
    "reminder_log",
    "challenge_week",
    "challenge_member",
}


def test_upgrade_downgrade_upgrade_roundtrip(scratch_db):
    url, cfg = scratch_db
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    eng = create_engine(url)
    try:
        with eng.connect() as conn:
            assert set(inspect(conn).get_table_names()) <= {"alembic_version"}
        command.upgrade(cfg, "head")
        with eng.connect() as conn:
            assert EXPECTED_TABLES <= set(inspect(conn).get_table_names())
    finally:
        eng.dispose()


def test_models_match_migration(migrated_engine):
    with migrated_engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == []


def test_alembic_check_clean(scratch_db):
    _, cfg = scratch_db
    command.upgrade(cfg, "head")
    command.check(cfg)


def test_seed_seasons(migrated_engine):
    with migrated_engine.connect() as conn:
        rows = conn.execute(
            text("SELECT year, status, starts_at, ends_at, config FROM season ORDER BY year")
        ).all()
    assert [(r.year, r.status) for r in rows] == [(2026, "archived"), (2027, "active")]
    assert rows[0].starts_at == datetime(2025, 12, 31, 23, tzinfo=UTC)
    assert rows[0].ends_at == datetime(2026, 12, 31, 23, tzinfo=UTC)
    assert rows[1].starts_at == rows[0].ends_at
    assert rows[1].ends_at == datetime(2027, 12, 31, 23, tzinfo=UTC)
    assert all(r.config == {} for r in rows)
