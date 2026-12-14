from sqlalchemy import create_engine, inspect

from alembic import command
from tests.models.conftest import _alembic_config, _scratch_database

INDEX = "ix_outbox_unlock_dedup"


def _outbox_indexes(eng) -> dict[str, dict]:
    with eng.connect() as conn:
        return {i["name"]: i for i in inspect(conn).get_indexes("outbox")}


def test_0003_upgrade_downgrade_and_check(engine):
    with _scratch_database(engine) as url, _alembic_config(url) as cfg:
        eng = create_engine(url)
        try:
            command.upgrade(cfg, "0002")
            assert INDEX not in _outbox_indexes(eng)
            command.upgrade(cfg, "0003")
            index = _outbox_indexes(eng)[INDEX]
            assert index["column_names"] == ["payload"]
            assert index["dialect_options"]["postgresql_using"] == "gin"
            assert "achievement_unlocked" in index["dialect_options"]["postgresql_where"]
            command.check(cfg)
            command.downgrade(cfg, "0002")
            assert INDEX not in _outbox_indexes(eng)
            assert "ix_outbox_pending" in _outbox_indexes(eng)
            command.upgrade(cfg, "head")
            command.check(cfg)
        finally:
            eng.dispose()
