import json
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime

import pytest
from sqlalchemy import text

from tests.api.conftest import DEC_14_2026, JAN_2_2027

DOMAIN_TABLES = ("FROM season", "FROM user_season_stats", "FROM poop_entry")


def _domain(log: list[tuple[str, dict]]) -> list[tuple[str, dict]]:
    return [(s, p) for s, p in log if any(t in s for t in DOMAIN_TABLES)]


def _plan_nodes(plan: dict) -> list[dict]:
    nodes = [plan]
    for child in plan.get("Plans", []):
        nodes += _plan_nodes(child)
    return nodes


@contextmanager
def _seqscan_off(session) -> Iterator[None]:
    # Tables hold a handful of rows, so the planner would pick a seq scan; forcing it shows
    # whether the query is able to use the index. The savepoint rollback undoes SET LOCAL.
    session.execute(text("SAVEPOINT plans"))
    session.execute(text("SET LOCAL enable_seqscan = off"))
    try:
        yield
    finally:
        session.execute(text("ROLLBACK TO SAVEPOINT plans"))


def _explain(session, statement: str, params: dict) -> list[dict]:
    plan = session.connection().exec_driver_sql(f"EXPLAIN (FORMAT JSON) {statement}", params)
    plan = plan.scalar()
    plan = json.loads(plan) if isinstance(plan, str) else plan
    return _plan_nodes(plan[0]["Plan"])


def _indexes_used(nodes: list[dict]) -> set[str]:
    return {n["Index Name"] for n in nodes if "Index Name" in n}


@pytest.fixture
def seeded(migrated_session, make_user, add_stats, add_entry):
    user = make_user(4242)
    add_stats(user, total=2, xp=30)
    add_entry(user, DEC_14_2026)
    add_entry(user, datetime(2026, 12, 14, 9, 0, tzinfo=UTC))
    # Realistic volume + ANALYZE, otherwise the planner has no statistics to choose indexes by.
    migrated_session.execute(
        text(
            "INSERT INTO app_user (telegram_id, is_member) "
            "SELECT 700000 + g, true FROM generate_series(1, 40) g"
        )
    )
    migrated_session.execute(
        text(
            "INSERT INTO poop_entry (user_id, season_id, occurred_at, consistency, size, "
            "location, xp_awarded, weight_g) "
            "SELECT u.id, s.id, s.starts_at + g * interval '10 hours', 'normale', 'media', "
            "'casa', 10, 180 "
            "FROM app_user u CROSS JOIN season s CROSS JOIN generate_series(1, 500) g "
            "WHERE s.year IN (2026, 2027)"
        )
    )
    migrated_session.execute(text("ANALYZE poop_entry"))
    return user


def test_hud_costs_three_domain_queries_all_indexed(
    client, auth, migrated_session, seeded, sql_log
):
    client.get("/me", headers=auth())
    sql_log.clear()
    assert client.get("/me", headers=auth()).status_code == 200
    queries = _domain(sql_log)
    assert len(queries) == 3, [s for s, _ in queries]
    _season_by_date, stats, today = queries
    assert "FROM poop_entry" in today[0] and "count(*)" in today[0]
    assert "FROM user_season_stats" in stats[0]

    with _seqscan_off(migrated_session):
        assert _indexes_used(_explain(migrated_session, *stats)) == {"pk_user_season_stats"}
    today_plan = _explain(migrated_session, *today)
    # The feed index also bounds a day by occurred_at; table statistics decide which one wins.
    assert len(_indexes_used(today_plan)) == 1
    assert _indexes_used(today_plan) <= {
        "ix_poop_entry_season_user_occurred",
        "ix_poop_entry_season_occurred",
    }
    scan = next(n for n in today_plan if "Index Name" in n)
    assert "occurred_at" in scan["Index Cond"]


def test_past_season_skips_the_today_query(client, auth, clock, seeded, sql_log):
    clock.now = JAN_2_2027
    client.get("/me?season=2026", headers=auth())
    sql_log.clear()
    assert client.get("/me?season=2026", headers=auth()).json()["today"] == 0
    assert not any("FROM poop_entry" in s for s, _ in sql_log)
    assert len(_domain(sql_log)) == 2


def test_has_data_is_one_indexed_exists_probe_per_listing(
    client, auth, migrated_session, seeded, sql_log
):
    client.get("/seasons", headers=auth())
    sql_log.clear()
    assert client.get("/seasons", headers=auth()).status_code == 200
    queries = _domain(sql_log)
    assert len(queries) == 2, [s for s, _ in queries]
    probe = queries[1]
    assert "EXISTS" in probe[0]

    with _seqscan_off(migrated_session):
        assert "ix_poop_entry_season_user_occurred" in _indexes_used(
            _explain(migrated_session, *probe)
        )
