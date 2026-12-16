from sqlalchemy import create_engine, inspect, text

from alembic import command
from tests.models.conftest import _alembic_config, _scratch_database

TABLES = {"challenge_week", "challenge_member"}


def _fks(insp, table: str) -> dict[str, str | None]:
    return {
        fk["referred_table"]: fk["options"].get("ondelete") for fk in insp.get_foreign_keys(table)
    }


def _seed(conn) -> None:
    season_id = conn.scalar(text("SELECT id FROM season WHERE year = 2027"))
    user_id = conn.scalar(
        text("INSERT INTO app_user (telegram_id) VALUES (1) RETURNING id"),
    )
    week_id = conn.scalar(
        text(
            "INSERT INTO challenge_week "
            "(season_id, week_start, week_end, kind, team_a, team_b, status) "
            "VALUES (:season, '2027-03-01', '2027-03-07', 'fasce', 'A', 'B', 'active') "
            "RETURNING id"
        ),
        {"season": season_id},
    )
    conn.execute(
        text("INSERT INTO challenge_member (week_id, user_id, team) VALUES (:week, :user, 'a')"),
        {"week": week_id, "user": user_id},
    )
    conn.execute(
        text(
            "INSERT INTO outbox (kind, payload, sent_at) VALUES "
            "('challenge_started', '{}', NULL), "
            "('challenge_closed', '{}', NULL), "
            "('challenge_closed', '{}', now()), "
            "('entry_created', '{}', NULL)"
        )
    )
    conn.commit()


def test_0012_drops_the_challenge_and_its_pending_announcements(engine):
    with _scratch_database(engine) as url, _alembic_config(url) as cfg:
        eng = create_engine(url)
        try:
            command.upgrade(cfg, "0011")
            with eng.connect() as conn:
                _seed(conn)

            command.upgrade(cfg, "0012")
            with eng.connect() as conn:
                assert not TABLES & set(inspect(conn).get_table_names())
                left = conn.execute(
                    text("SELECT kind, sent_at IS NOT NULL FROM outbox ORDER BY kind, id")
                ).all()
            assert [tuple(r) for r in left] == [
                ("challenge_closed", True),
                ("entry_created", False),
            ]

            command.downgrade(cfg, "0011")
            with eng.connect() as conn:
                insp = inspect(conn)
                assert TABLES <= set(insp.get_table_names())
                assert insp.get_pk_constraint("challenge_week")["constrained_columns"] == ["id"]
                assert insp.get_pk_constraint("challenge_member")["constrained_columns"] == [
                    "week_id",
                    "user_id",
                ]
                uniques = insp.get_unique_constraints("challenge_week")
                assert [(u["name"], u["column_names"]) for u in uniques] == [
                    ("uq_challenge_week_season_id_week_start", ["season_id", "week_start"])
                ]
                assert {c["name"] for c in insp.get_check_constraints("challenge_week")} == {
                    "ck_challenge_week_week_end_after_start"
                }
                assert {c["name"] for c in insp.get_check_constraints("challenge_member")} == {
                    "ck_challenge_member_team_values"
                }
                assert _fks(insp, "challenge_week") == {"season": "RESTRICT"}
                assert _fks(insp, "challenge_member") == {
                    "challenge_week": "CASCADE",
                    "app_user": "RESTRICT",
                }
                assert conn.scalar(text("SELECT count(*) FROM challenge_week")) == 0

            command.upgrade(cfg, "head")
            command.check(cfg)
        finally:
            eng.dispose()
