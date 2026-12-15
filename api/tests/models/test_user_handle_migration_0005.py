import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from alembic import command
from tests.models.conftest import _alembic_config, _scratch_database


def test_0005_backfills_distinct_handles_and_downgrades(engine):
    with _scratch_database(engine) as url, _alembic_config(url) as cfg:
        eng = create_engine(url)
        try:
            command.upgrade(cfg, "0004")
            with eng.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO app_user (telegram_id) "
                        "SELECT 9000 + g FROM generate_series(1, 5) g"
                    )
                )
            command.upgrade(cfg, "0005")
            with eng.connect() as conn:
                handles = conn.scalars(text("SELECT handle FROM app_user")).all()
                assert len(handles) == len(set(handles)) == 5
                assert "handle" in {c["name"] for c in inspect(conn).get_columns("app_user")}
            with eng.begin() as conn:
                conn.execute(text("INSERT INTO app_user (telegram_id) VALUES (9100)"))
            with eng.connect() as conn:
                assert conn.scalar(text("SELECT handle FROM app_user WHERE telegram_id = 9100"))
                first = conn.scalar(text("SELECT handle FROM app_user ORDER BY id LIMIT 1"))
            with pytest.raises(IntegrityError), eng.begin() as conn:
                conn.execute(
                    text("INSERT INTO app_user (telegram_id, handle) VALUES (9101, :h)"),
                    {"h": first},
                )
            command.check(cfg)
            command.downgrade(cfg, "0004")
            with eng.connect() as conn:
                assert "handle" not in {c["name"] for c in inspect(conn).get_columns("app_user")}
            command.upgrade(cfg, "head")
            command.check(cfg)
        finally:
            eng.dispose()
