from sqlalchemy import create_engine, inspect, text

from alembic import command
from tests.models.conftest import _alembic_config, _scratch_database

INDEX = "ix_water_log_user_local_date"


def test_0011_drops_water_log_and_downgrade_recreates_it(engine):
    with _scratch_database(engine) as url, _alembic_config(url) as cfg:
        eng = create_engine(url)
        try:
            command.upgrade(cfg, "0010")
            with eng.connect() as conn:
                insp = inspect(conn)
                assert "water_log" in insp.get_table_names()
                assert "water" in {c["name"] for c in insp.get_columns("reminder_pref")}
            command.upgrade(cfg, "0011")
            with eng.connect() as conn:
                insp = inspect(conn)
                assert "water_log" not in insp.get_table_names()
                assert "water" in {c["name"] for c in insp.get_columns("reminder_pref")}
            command.downgrade(cfg, "0010")
            with eng.connect() as conn:
                insp = inspect(conn)
                indexes = {i["name"]: i for i in insp.get_indexes("water_log")}
                assert indexes[INDEX]["column_names"] == ["user_id", "local_date"]
                fks = insp.get_foreign_keys("water_log")
                assert {fk["options"].get("ondelete") for fk in fks} == {"RESTRICT"}
                checks = {c["name"] for c in insp.get_check_constraints("water_log")}
                assert checks == {"ck_water_log_amount_ml_range"}
                generated = conn.scalar(
                    text(
                        "SELECT is_generated FROM information_schema.columns "
                        "WHERE table_name = 'water_log' AND column_name = 'local_date'"
                    )
                )
                assert generated == "ALWAYS"
            command.upgrade(cfg, "head")
            command.check(cfg)
        finally:
            eng.dispose()
