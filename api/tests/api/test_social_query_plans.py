import json
import re
from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from sqlalchemy import text

FEED_INDEX = "ix_poop_entry_season_occurred"
DOMAIN_TABLES = ("FROM season", "FROM poop_entry", "FROM entry_reaction")
GROUP_SIZES = (3, 40)
CALLER_TELEGRAM_ID = 4242


def _domain(log: list[tuple[str, dict]]) -> list[tuple[str, dict]]:
    return [(s, p) for s, p in log if any(t in s for t in DOMAIN_TABLES)]


def _tables(log: list[tuple[str, dict]]) -> list[str]:
    return [m.group(1) for s, _ in _domain(log) if (m := re.search(r"\bFROM (\w+)", s))]


def _plan_nodes(plan: dict) -> list[dict]:
    nodes = [plan]
    for child in plan.get("Plans", []):
        nodes += _plan_nodes(child)
    return nodes


def _explain(session, statement: str, params: dict) -> list[dict]:
    plan = session.connection().exec_driver_sql(f"EXPLAIN (FORMAT JSON) {statement}", params)
    plan = plan.scalar()
    plan = json.loads(plan) if isinstance(plan, str) else plan
    return _plan_nodes(plan[0]["Plan"])


@contextmanager
def _seqscan_off(session) -> Iterator[None]:
    # A few thousand rows may still tempt the planner into a seq scan; forcing it off shows
    # whether the query is able to use the index. The savepoint rollback undoes SET LOCAL.
    session.execute(text("SAVEPOINT plans"))
    session.execute(text("SET LOCAL enable_seqscan = off"))
    try:
        yield
    finally:
        session.execute(text("ROLLBACK TO SAVEPOINT plans"))


def _indexes_used(nodes: list[dict]) -> set[str]:
    return {n["Index Name"] for n in nodes if "Index Name" in n}


def _populate(session, players: int, per_player: int = 300, first: int = 1) -> None:
    before = session.scalar(text("SELECT coalesce(max(id), 0) FROM poop_entry"))
    session.execute(
        text(
            "INSERT INTO app_user (telegram_id, username, is_member) "
            "SELECT 700000 + g, 'bulk' || g, true "
            "FROM generate_series(CAST(:first AS int), CAST(:last AS int)) g"
        ),
        {"first": first, "last": first + players - 1},
    )
    session.execute(
        text(
            "INSERT INTO poop_entry (user_id, season_id, occurred_at, consistency, size, "
            "location, xp_awarded, weight_g, lat, lng) "
            "SELECT u.id, s.id, s.starts_at + (g * 100 + u.id) * interval '1 minute', "
            "'normale', 'media', CASE WHEN g % 4 = 0 THEN 'casa' ELSE 'lavoro' END, 10, 180, "
            "45 + (g % 50) * 0.01, 9 + ((g + u.id) % 40) * 0.01 "
            "FROM app_user u CROSS JOIN season s "
            "CROSS JOIN generate_series(1, CAST(:per AS int)) g "
            "WHERE s.year = 2026 AND u.telegram_id BETWEEN 700000 + :first AND 700000 + :last"
        ),
        {"per": per_player, "first": first, "last": first + players - 1},
    )
    session.execute(
        text(
            "INSERT INTO entry_reaction (entry_id, user_id, emoji) "
            "SELECT e.id, e.user_id, r.emoji FROM poop_entry e "
            "JOIN (VALUES ('flush', 3), ('naso', 5), ('rispetto', 7)) AS r(emoji, step) "
            "ON e.id % r.step = 0 WHERE e.id > :before"
        ),
        {"before": before},
    )
    for table in ("poop_entry", "entry_reaction", "app_user"):
        session.execute(text(f"ANALYZE {table}"))


@pytest.fixture
def caller(make_user):
    return make_user(CALLER_TELEGRAM_ID, username="mario", first_name="Mario")


def _first_page_cursor(client, auth, limit: int = 20) -> str:
    return client.get(f"/feed?limit={limit}", headers=auth()).json()["next_cursor"]


def test_feed_is_the_same_three_queries_whatever_the_group_and_page_size(
    client, auth, migrated_session, caller, sql_log
):
    for phase in ("small group", "large group"):
        if phase == "small group":
            _populate(migrated_session, 3, per_player=30)
        else:
            _populate(migrated_session, 37, first=100)
        for query in ("?limit=1", "?limit=20", "?limit=50"):
            client.get(f"/feed{query}", headers=auth())
            sql_log.clear()
            assert client.get(f"/feed{query}", headers=auth()).status_code == 200
            assert _tables(sql_log) == ["season", "poop_entry", "entry_reaction"], (phase, query)


def test_an_empty_page_skips_the_reaction_query(client, auth, caller, sql_log):
    client.get("/feed?season=2027", headers=auth())
    sql_log.clear()
    assert client.get("/feed?season=2027", headers=auth()).json()["items"] == []
    assert _tables(sql_log) == ["season", "poop_entry"]


def test_a_cursor_page_costs_the_same_queries(client, auth, migrated_session, caller, sql_log):
    _populate(migrated_session, 40)
    cursor = _first_page_cursor(client, auth)
    sql_log.clear()
    response = client.get(f"/feed?limit=20&cursor={cursor}", headers=auth())
    assert response.status_code == 200 and len(response.json()["items"]) == 20
    assert _tables(sql_log) == ["season", "poop_entry", "entry_reaction"]


def test_feed_items_come_from_one_query_walking_the_feed_index_in_order(
    client, auth, migrated_session, caller, sql_log
):
    _populate(migrated_session, 40)
    cursor = _first_page_cursor(client, auth)
    for query in ("?limit=20", f"?limit=20&cursor={cursor}"):
        sql_log.clear()
        client.get(f"/feed{query}", headers=auth())
        items = [q for q in _domain(sql_log) if "FROM poop_entry" in q[0]]
        assert len(items) == 1
        sql = items[0][0]
        assert "ORDER BY poop_entry.occurred_at DESC, poop_entry.id DESC" in sql
        assert "LIMIT" in sql and "deleted_at IS NULL" in sql
        nodes = _explain(migrated_session, *items[0])
        assert FEED_INDEX in _indexes_used(nodes)
        assert not any(n["Node Type"] in ("Sort", "Incremental Sort") for n in nodes)
        assert not any(
            n["Node Type"] == "Seq Scan" and n["Relation Name"] == "poop_entry" for n in nodes
        )
        with _seqscan_off(migrated_session):
            assert FEED_INDEX in _indexes_used(_explain(migrated_session, *items[0]))
    paged = next(n for n in nodes if n.get("Index Name") == FEED_INDEX)
    assert "ROW(occurred_at, id) <" in paged["Index Cond"]


def test_reaction_summary_is_one_query_on_the_reaction_primary_key(
    client, auth, migrated_session, caller, sql_log
):
    _populate(migrated_session, 40)
    sql_log.clear()
    client.get("/feed?limit=50", headers=auth())
    summaries = [q for q in _domain(sql_log) if "FROM entry_reaction" in q[0]]
    assert len(summaries) == 1
    sql = summaries[0][0]
    assert "GROUP BY entry_reaction.entry_id, entry_reaction.emoji" in sql
    assert "pk_entry_reaction" in _indexes_used(_explain(migrated_session, *summaries[0]))
    with _seqscan_off(migrated_session):
        assert "pk_entry_reaction" in _indexes_used(_explain(migrated_session, *summaries[0]))


def test_geo_costs_the_same_queries_whatever_the_group_size(
    client, auth, migrated_session, caller, sql_log
):
    counts = []
    for players in GROUP_SIZES:
        if players == GROUP_SIZES[-1]:
            _populate(migrated_session, players)
        client.get("/geo?scope=all", headers=auth())
        sql_log.clear()
        assert client.get("/geo?scope=all", headers=auth()).status_code == 200
        counts.append(_tables(sql_log))
    assert counts == [["season", "poop_entry"]] * 2
    sql_log.clear()
    client.get("/geo?scope=mine", headers=auth())
    assert _tables(sql_log) == ["season", "poop_entry"]


def test_geo_points_are_one_season_scoped_index_scan_joined_to_their_authors(
    client, auth, migrated_session, caller, sql_log
):
    _populate(migrated_session, 40)
    client.get("/geo?scope=all", headers=auth())
    sql_log.clear()
    body = client.get("/geo?scope=all", headers=auth()).json()
    assert body["points"]
    points = [q for q in _domain(sql_log) if "FROM poop_entry" in q[0]]
    assert len(points) == 1
    sql = points[0][0]
    assert "JOIN app_user" in sql and "LIMIT" in sql and "deleted_at IS NULL" in sql
    assert "ORDER BY poop_entry.occurred_at DESC, poop_entry.id DESC" in sql
    assert "note_private" in sql and "accuracy" not in sql
    assert "poop_entry.season_id =" in sql
    # Every row sits in one season, so left alone the planner may rightly scan the table; with
    # scans off the query must be able to reach poop_entry through its partial indexes alone.
    with _seqscan_off(migrated_session):
        nodes = _explain(migrated_session, *points[0])
    assert [n["Relation Name"] for n in nodes if n.get("Relation Name") == "poop_entry"] == [
        "poop_entry"
    ]
    assert not any(
        n["Node Type"] == "Seq Scan" and n.get("Relation Name") == "poop_entry" for n in nodes
    )
    assert any(i.startswith("ix_poop_entry_") for i in _indexes_used(nodes))
