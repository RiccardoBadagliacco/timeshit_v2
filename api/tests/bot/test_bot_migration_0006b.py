import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from alembic import command

REVISION = "0006b"
PREVIOUS = "0005"


def outbox_columns(conn) -> set[str]:
    return {c["name"] for c in inspect(conn).get_columns("outbox")}


def test_upgrade_downgrade_roundtrip_and_models_match(scratch_db):
    url, cfg = scratch_db
    eng = create_engine(url)
    try:
        command.upgrade(cfg, PREVIOUS)
        with eng.connect() as conn:
            assert "bot_message" not in inspect(conn).get_table_names()
            assert not {"next_attempt_at", "failed_at"} & outbox_columns(conn)

        command.upgrade(cfg, REVISION)
        with eng.connect() as conn:
            insp = inspect(conn)
            columns = {c["name"]: c for c in insp.get_columns("bot_message")}
            assert list(columns) == [
                "outbox_kind",
                "entry_id",
                "chat_id",
                "message_id",
                "created_at",
            ]
            assert not any(c["nullable"] for c in columns.values())
            assert insp.get_pk_constraint("bot_message")["constrained_columns"] == [
                "outbox_kind",
                "entry_id",
            ]
            assert {"next_attempt_at", "failed_at"} <= outbox_columns(conn)

        command.downgrade(cfg, PREVIOUS)
        with eng.connect() as conn:
            assert "bot_message" not in inspect(conn).get_table_names()
            assert not {"next_attempt_at", "failed_at"} & outbox_columns(conn)

        command.upgrade(cfg, "head")
        command.check(cfg)
    finally:
        eng.dispose()


def test_one_announcement_per_entry_and_it_follows_the_entry(scratch_db):
    url, cfg = scratch_db
    command.upgrade(cfg, "head")
    eng = create_engine(url)
    try:
        with eng.begin() as conn:
            user_id = conn.scalar(
                text("INSERT INTO app_user (telegram_id) VALUES (1) RETURNING id")
            )
            entry_id = conn.scalar(
                text(
                    "INSERT INTO poop_entry (user_id, season_id, occurred_at, consistency, size,"
                    " location, xp_awarded, weight_g) SELECT :u, id, now(), 'normale', 'media',"
                    " 'casa', 1, 1 FROM season LIMIT 1 RETURNING id"
                ),
                {"u": user_id},
            )
            insert = text(
                "INSERT INTO bot_message (outbox_kind, entry_id, chat_id, message_id)"
                " VALUES ('entry_created', :e, -1, 5)"
            )
            conn.execute(insert, {"e": entry_id})
        with pytest.raises(IntegrityError), eng.begin() as conn:
            conn.execute(insert, {"e": entry_id})
        with pytest.raises(IntegrityError), eng.begin() as conn:
            conn.execute(insert, {"e": entry_id + 1000})
        with eng.begin() as conn:
            conn.execute(text("DELETE FROM poop_entry WHERE id = :e"), {"e": entry_id})
            assert conn.scalar(text("SELECT count(*) FROM bot_message")) == 0
    finally:
        eng.dispose()
