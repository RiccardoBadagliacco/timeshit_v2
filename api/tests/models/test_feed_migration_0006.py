import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from alembic import command
from tests.models.conftest import _alembic_config, _scratch_database

FEED_INDEX = "ix_poop_entry_season_occurred"


def _seed_entries(eng, count: int) -> None:
    with eng.begin() as conn:
        conn.execute(text("INSERT INTO app_user (telegram_id) VALUES (9001)"))
        conn.execute(
            text(
                "INSERT INTO poop_entry (user_id, season_id, occurred_at, consistency, size, "
                "location, xp_awarded, weight_g) "
                "SELECT u.id, s.id, s.starts_at + g * interval '1 hour', 'normale', 'media', "
                "'casa', 10, 180 FROM app_user u, season s, generate_series(1, :n) g "
                "WHERE s.year = 2026"
            ),
            {"n": count},
        )


def test_0006_backfills_distinct_public_ids_and_downgrades(engine):
    with _scratch_database(engine) as url, _alembic_config(url) as cfg:
        eng = create_engine(url)
        try:
            command.upgrade(cfg, "0005")
            _seed_entries(eng, 6)
            command.upgrade(cfg, "0006")
            with eng.connect() as conn:
                ids = conn.scalars(text("SELECT public_id FROM poop_entry")).all()
                assert len(ids) == len(set(ids)) == 6
                insp = inspect(conn)
                assert "public_id" in {c["name"] for c in insp.get_columns("poop_entry")}
                assert "entry_reaction" in insp.get_table_names()
                feed = {i["name"]: i for i in insp.get_indexes("poop_entry")}[FEED_INDEX]
                assert feed["column_names"] == ["season_id", "occurred_at", "id"]
                assert feed["column_sorting"] == {"occurred_at": ("desc",), "id": ("desc",)}
                assert feed["dialect_options"]["postgresql_where"] == "(deleted_at IS NULL)"
                reaction_fks = insp.get_foreign_keys("entry_reaction")
                assert {fk["referred_table"]: fk["options"]["ondelete"] for fk in reaction_fks} == {
                    "poop_entry": "CASCADE",
                    "app_user": "RESTRICT",
                }
                pk = insp.get_pk_constraint("entry_reaction")
                assert pk["constrained_columns"] == ["entry_id", "user_id", "emoji"]
            with eng.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO poop_entry (user_id, season_id, occurred_at, consistency, "
                        "size, location, xp_awarded, weight_g) "
                        "SELECT user_id, season_id, now(), 'normale', 'media', 'casa', 1, 1 "
                        "FROM poop_entry LIMIT 1"
                    )
                )
            with eng.connect() as conn:
                assert conn.scalar(text("SELECT count(DISTINCT public_id) FROM poop_entry")) == 7
                first = conn.scalar(text("SELECT public_id FROM poop_entry ORDER BY id LIMIT 1"))
            with pytest.raises(IntegrityError), eng.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO poop_entry (user_id, season_id, occurred_at, consistency, "
                        "size, location, xp_awarded, weight_g, public_id) "
                        "SELECT user_id, season_id, now(), 'normale', 'media', 'casa', 1, 1, :p "
                        "FROM poop_entry LIMIT 1"
                    ),
                    {"p": first},
                )
            command.check(cfg)
            command.downgrade(cfg, "0005")
            with eng.connect() as conn:
                insp = inspect(conn)
                assert "public_id" not in {c["name"] for c in insp.get_columns("poop_entry")}
                assert "entry_reaction" not in insp.get_table_names()
                assert FEED_INDEX not in {i["name"] for i in insp.get_indexes("poop_entry")}
            command.upgrade(cfg, "head")
            command.check(cfg)
        finally:
            eng.dispose()


def test_reaction_is_unique_per_entry_user_and_emoji(engine):
    with _scratch_database(engine) as url, _alembic_config(url) as cfg:
        eng = create_engine(url)
        try:
            command.upgrade(cfg, "head")
            _seed_entries(eng, 1)
            insert = text(
                "INSERT INTO entry_reaction (entry_id, user_id, emoji) "
                "SELECT id, user_id, :e FROM poop_entry"
            )
            with eng.begin() as conn:
                conn.execute(insert, {"e": "flush"})
                conn.execute(insert, {"e": "naso"})
            with pytest.raises(IntegrityError), eng.begin() as conn:
                conn.execute(insert, {"e": "flush"})
            with pytest.raises(IntegrityError), eng.begin() as conn:
                conn.execute(insert, {"e": ""})
            with eng.begin() as conn:
                conn.execute(text("DELETE FROM poop_entry"))
                assert conn.scalar(text("SELECT count(*) FROM entry_reaction")) == 0
        finally:
            eng.dispose()
