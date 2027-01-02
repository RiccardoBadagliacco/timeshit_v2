from sqlalchemy import create_engine, text

from alembic import command
from tests.models.conftest import _alembic_config, _scratch_database

SWITCHES = "golden_hour, water, overtake, sunday_bulletin"


def test_0013_switches_every_reminder_off_and_keeps_the_blocked_dm_mark(engine):
    with _scratch_database(engine) as url, _alembic_config(url) as cfg:
        eng = create_engine(url)
        try:
            command.upgrade(cfg, "0012")
            with eng.connect() as conn:
                blocked, chose = (
                    conn.scalar(
                        text("INSERT INTO app_user (telegram_id) VALUES (:t) RETURNING id"),
                        {"t": t},
                    )
                    for t in (1, 2)
                )
                conn.execute(
                    text("INSERT INTO reminder_pref (user_id, dm_blocked_at) VALUES (:u, now())"),
                    {"u": blocked},
                )
                conn.execute(
                    text("INSERT INTO reminder_pref (user_id, sunday_bulletin) VALUES (:u, true)"),
                    {"u": chose},
                )
                conn.commit()
                before = conn.execute(text(f"SELECT {SWITCHES} FROM reminder_pref")).all()
            assert [tuple(r) for r in before] == [
                (True, True, True, False),
                (True, True, True, True),
            ]

            command.upgrade(cfg, "0013")
            with eng.connect() as conn:
                after = conn.execute(
                    text(
                        f"SELECT {SWITCHES}, dm_blocked_at IS NOT NULL FROM reminder_pref "
                        "ORDER BY user_id"
                    )
                ).all()
                conn.execute(text("INSERT INTO app_user (telegram_id) VALUES (3)"))
                conn.execute(
                    text(
                        "INSERT INTO reminder_pref (user_id) "
                        "SELECT id FROM app_user WHERE telegram_id = 3"
                    )
                )
                fresh = conn.execute(
                    text(
                        f"SELECT {SWITCHES} FROM reminder_pref "
                        "JOIN app_user ON app_user.id = user_id WHERE telegram_id = 3"
                    )
                ).one()
            assert [tuple(r) for r in after] == [
                (False, False, False, False, True),
                (False, False, False, False, False),
            ]
            assert tuple(fresh) == (False, False, False, False)
        finally:
            eng.dispose()
