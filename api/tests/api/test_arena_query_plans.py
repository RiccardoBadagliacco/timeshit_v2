import json
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime

import pytest
from sqlalchemy import select, text

from app.models import AppUser, UserAchievement
from app.services.season_catalog import ensure_season_catalog
from app.services.seasons import season_by_year
from tests.api.arena_support import TELEGRAM_ID
from tests.api.conftest import DEC_14_2026

DOMAIN_TABLES = (
    "FROM season",
    "FROM user_season_stats",
    "FROM poop_entry",
    "FROM user_achievement",
)
GROUP_SIZES = (3, 40)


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


def _relations(nodes: list[dict]) -> set[str]:
    return {n["Relation Name"] for n in nodes if "Relation Name" in n}


def _indexes_used(nodes: list[dict]) -> set[str]:
    return {n["Index Name"] for n in nodes if "Index Name" in n}


def _populate(session, players: int) -> None:
    """`players` active users in both seasons, 500 entries each (the caller too), then ANALYZE.

    Every user having the same volume keeps the planner's choice between the two poop_entry
    indexes independent of which rows ANALYZE happens to sample.
    """
    session.execute(
        text(
            "INSERT INTO app_user (telegram_id, username, is_member) "
            "SELECT 700000 + g, 'bulk' || g, true FROM generate_series(1, :n) g"
        ),
        {"n": players},
    )
    session.execute(
        text(
            "INSERT INTO poop_entry (user_id, season_id, occurred_at, consistency, size, "
            "location, xp_awarded, weight_g) "
            "SELECT u.id, s.id, s.starts_at + g * interval '10 hours', 'normale', 'media', "
            "'casa', 10, 180 "
            "FROM app_user u CROSS JOIN season s CROSS JOIN generate_series(1, 500) g "
            "WHERE s.year IN (2026, 2027)"
        )
    )
    session.execute(
        text(
            "INSERT INTO user_season_stats (user_id, season_id, total, xp, weight_g, streak_max) "
            "SELECT u.id, s.id, 500, 5000 + u.id, 90000 + u.id, 7 "
            "FROM app_user u CROSS JOIN season s "
            "WHERE s.year IN (2026, 2027) AND u.username LIKE 'bulk%'"
        )
    )
    for table in ("poop_entry", "user_season_stats", "app_user"):
        session.execute(text(f"ANALYZE {table}"))


@pytest.fixture
def populate(migrated_session, make_user, add_stats, add_entry):
    me = make_user(TELEGRAM_ID, username="mario", first_name="Mario")
    add_stats(me, total=2, weight_g=360, xp=30)
    add_entry(me, DEC_14_2026)
    add_entry(me, datetime(2026, 12, 14, 9, 0, tzinfo=UTC))

    def _fill(players: int) -> None:
        _populate(migrated_session, players)

    return _fill


def test_arena_is_one_stats_query_whatever_the_group_size(
    client, auth, migrated_session, populate, sql_log
):
    counts = {}
    for players in GROUP_SIZES:
        if players == GROUP_SIZES[-1]:
            populate(players)
        client.get("/arena", headers=auth())
        sql_log.clear()
        assert client.get("/arena", headers=auth()).status_code == 200
        counts[players] = [s for s, _ in _domain(sql_log)]
    assert len(counts[GROUP_SIZES[0]]) == len(counts[GROUP_SIZES[1]]) == 2, counts
    season, standings = _domain(sql_log)
    assert "FROM season" in season[0]
    assert "FROM user_season_stats" in standings[0] and "JOIN app_user" in standings[0]
    assert "poop_entry" not in standings[0]

    nodes = _explain(migrated_session, *standings)
    assert _relations(nodes) == {"user_season_stats", "app_user"}
    with _seqscan_off(migrated_session):
        assert "ix_poop_entry_season_user_occurred" not in _indexes_used(
            _explain(migrated_session, *standings)
        )


def test_duel_costs_the_same_two_queries(client, auth, populate, sql_log):
    populate(40)
    handle = client.get("/arena", headers=auth()).json()["leaderboard"][0]["user"]["handle"]
    client.get(f"/arena/duel?opponent={handle}", headers=auth())
    sql_log.clear()
    assert client.get(f"/arena/duel?opponent={handle}", headers=auth()).status_code == 200
    assert len(_domain(sql_log)) == 2, [s for s, _ in _domain(sql_log)]
    sql_log.clear()
    unknown = "00000000-0000-0000-0000-000000000000"
    assert client.get(f"/arena/duel?opponent={unknown}", headers=auth()).status_code == 404
    assert len(_domain(sql_log)) == 2
    sql_log.clear()
    assert client.get("/arena/duel?opponent=nobody", headers=auth()).status_code == 404
    assert _domain(sql_log) == []


def test_wrapped_query_count_does_not_grow_with_the_group(
    client, auth, migrated_session, populate, sql_log
):
    counts = []
    for players in GROUP_SIZES:
        if players == GROUP_SIZES[-1]:
            populate(players)
        client.get("/wrapped", headers=auth())
        sql_log.clear()
        assert client.get("/wrapped", headers=auth()).status_code == 200
        counts.append(len(_domain(sql_log)))
    # season, standings, caller stats, rhythm scan, unlocks: no trophy held, so no rarity scans.
    assert counts == [5, 5]


def test_wrapped_rhythm_is_one_indexed_grouped_scan(
    client, auth, migrated_session, populate, sql_log
):
    populate(40)
    client.get("/wrapped", headers=auth())
    sql_log.clear()
    client.get("/wrapped", headers=auth())
    rhythm = [q for q in _domain(sql_log) if "FROM poop_entry" in q[0]]
    assert len(rhythm) == 1
    assert "GROUP BY" in rhythm[0][0] and "count(*)" in rhythm[0][0]

    plan = _explain(migrated_session, *rhythm[0])
    assert _indexes_used(plan) == {"ix_poop_entry_season_user_occurred"}
    with _seqscan_off(migrated_session):
        assert "ix_poop_entry_season_user_occurred" in _indexes_used(
            _explain(migrated_session, *rhythm[0])
        )


def test_wrapped_with_trophies_adds_only_the_rarity_scans(
    client, auth, migrated_session, populate, sql_log
):
    populate(40)
    season = season_by_year(migrated_session, 2026)
    ensure_season_catalog(migrated_session, season)
    me_id = migrated_session.scalar(select(AppUser.id).where(AppUser.telegram_id == TELEGRAM_ID))
    for code in ("first", "five", "ten"):
        migrated_session.add(
            UserAchievement(
                user_id=me_id,
                season_id=season.id,
                code=code,
                source="engine",
                unlocked_at=DEC_14_2026,
            )
        )
    migrated_session.flush()
    client.get("/wrapped", headers=auth())
    sql_log.clear()
    assert client.get("/wrapped", headers=auth()).json()["top_trophy"]["code"] == "ten"
    assert len(_domain(sql_log)) == 5 + 2
