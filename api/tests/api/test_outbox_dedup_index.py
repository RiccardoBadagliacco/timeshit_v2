from sqlalchemy import select, text

from app.models import Season
from app.services import entries as svc
from tests.api.test_me_query_plans import _explain, _indexes_used, _seqscan_off


def test_unlock_dedup_probe_is_served_by_the_partial_gin_index(migrated_session, sql_log):
    season = migrated_session.scalars(select(Season).where(Season.year == 2026)).one()
    migrated_session.execute(
        text(
            "INSERT INTO outbox (kind, payload) "
            "SELECT 'entry_created', jsonb_build_object('user_id', g, 'season_year', 2026) "
            "FROM generate_series(1, 500) g"
        )
    )
    migrated_session.execute(text("ANALYZE outbox"))
    sql_log.clear()

    assert svc.unlock_already_queued(migrated_session, 7, season.year, "first") is False

    (probe,) = [(s, p) for s, p in sql_log if "FROM outbox" in s]
    with _seqscan_off(migrated_session):
        nodes = _explain(migrated_session, probe[0], probe[1])
    assert "ix_outbox_unlock_dedup" in _indexes_used(nodes)
    assert "achievement_unlocked" in probe[0]
