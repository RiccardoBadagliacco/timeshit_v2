from sqlalchemy import text

from app.services.season_catalog import ensure_season_catalog
from app.services.seasons import season_by_year
from tests.api.test_me_query_plans import _explain, _indexes_used, _seqscan_off

TABLES = ("FROM poop_entry", "FROM user_achievement", "FROM user_season_stats")


def _domain(log):
    return [(s, p) for s, p in log if any(t in s for t in TABLES)]


def _seed(session, make_user):
    me = make_user(4242)
    session.execute(
        text(
            "INSERT INTO app_user (telegram_id, is_member) "
            "SELECT 900000 + g, true FROM generate_series(1, 40) g"
        )
    )
    season = season_by_year(session, 2026)
    ensure_season_catalog(session, season)
    session.execute(
        text(
            "INSERT INTO poop_entry (user_id, season_id, occurred_at, consistency, size, "
            "location, xp_awarded, weight_g) "
            "SELECT u.id, :sid, :start + g * interval '10 hours', 'normale', 'media', "
            "'casa', 10, 180 FROM app_user u CROSS JOIN generate_series(1, 300) g"
        ),
        {"sid": season.id, "start": season.starts_at},
    )
    session.execute(
        text(
            "INSERT INTO user_season_stats (user_id, season_id, total) "
            "SELECT id, :sid, 300 FROM app_user"
        ),
        {"sid": season.id},
    )
    session.execute(
        text(
            "INSERT INTO user_achievement (user_id, season_id, code, source) "
            "SELECT u.id, :sid, d.code, 'engine' FROM app_user u "
            "CROSS JOIN achievement_def d WHERE d.season_id = :sid AND d.hidden = false"
        ),
        {"sid": season.id},
    )
    for table in ("app_user", "poop_entry", "user_season_stats", "user_achievement"):
        session.execute(text(f"ANALYZE {table}"))
    return me, season


def test_trophies_cost_a_fixed_number_of_queries_whatever_the_unlock_count(
    client, auth, migrated_session, make_user, sql_log
):
    me, season = _seed(migrated_session, make_user)
    migrated_session.execute(
        text("DELETE FROM user_achievement WHERE user_id = :uid"), {"uid": me.id}
    )
    client.get("/achievements", headers=auth())
    sql_log.clear()
    assert client.get("/achievements", headers=auth()).status_code == 200
    few = len(_domain(sql_log))

    migrated_session.execute(
        text(
            "INSERT INTO user_achievement (user_id, season_id, code, source) "
            "SELECT :uid, :sid, code, 'engine' FROM achievement_def "
            "WHERE season_id = :sid AND hidden = false"
        ),
        {"uid": me.id, "sid": season.id},
    )
    sql_log.clear()
    assert client.get("/achievements", headers=auth()).status_code == 200
    many = _domain(sql_log)
    assert len(many) == few == 4, [s for s, _ in many]
    assert sum("FROM poop_entry" in s for s, _ in many) == 1


def test_my_unlocks_and_my_entries_are_read_through_their_indexes(
    client, auth, migrated_session, make_user, sql_log
):
    _seed(migrated_session, make_user)
    client.get("/achievements", headers=auth())
    sql_log.clear()
    client.get("/achievements", headers=auth())
    queries = _domain(sql_log)
    unlocks = next(
        q for q in queries if "FROM user_achievement" in q[0] and "GROUP BY" not in q[0]
    )
    entries = next(q for q in queries if "FROM poop_entry" in q[0])

    with _seqscan_off(migrated_session):
        assert _indexes_used(_explain(migrated_session, *unlocks)) == {
            "uq_user_achievement_user_id_season_id_code"
        }
        used = _indexes_used(_explain(migrated_session, *entries))
        assert used and used <= {"ix_poop_entry_season_user_occurred", "ix_poop_entry_user"}


def test_me_counts_trophies_through_the_unique_index(
    client, auth, migrated_session, make_user, sql_log
):
    _seed(migrated_session, make_user)
    client.get("/me", headers=auth())
    sql_log.clear()
    client.get("/me", headers=auth())
    (count,) = [q for q in sql_log if "FROM user_achievement" in q[0]]
    assert "count(*)" in count[0]
    with _seqscan_off(migrated_session):
        assert _indexes_used(_explain(migrated_session, *count)) == {
            "uq_user_achievement_user_id_season_id_code"
        }
