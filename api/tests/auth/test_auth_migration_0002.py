from sqlalchemy import create_engine, inspect

from alembic import command
from tests.models.conftest import _alembic_config, _scratch_database

AUTH_TABLES = {"login_token", "web_session"}


def test_0002_upgrade_downgrade_and_check(engine):
    with _scratch_database(engine) as url, _alembic_config(url) as cfg:
        eng = create_engine(url)
        try:
            command.upgrade(cfg, "0001")
            with eng.connect() as conn:
                assert not AUTH_TABLES & set(inspect(conn).get_table_names())
            command.upgrade(cfg, "0002")
            with eng.connect() as conn:
                insp = inspect(conn)
                assert AUTH_TABLES <= set(insp.get_table_names())
                indexes = {i["name"]: i for i in insp.get_indexes("web_session")}
                active = indexes["ix_web_session_user_active"]
                assert "revoked_at IS NULL" in active["dialect_options"]["postgresql_where"]
                fks = insp.get_foreign_keys("web_session")
                assert fks[0]["options"].get("ondelete") == "RESTRICT"
            command.check(cfg)
            command.downgrade(cfg, "0001")
            with eng.connect() as conn:
                assert not AUTH_TABLES & set(inspect(conn).get_table_names())
            command.upgrade(cfg, "head")
            command.check(cfg)
        finally:
            eng.dispose()
