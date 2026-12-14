from sqlalchemy import text

from tests.api.test_me_query_plans import _explain, _indexes_used, _seqscan_off

WATER = "FROM water_log"


def _water(log):
    return [(s, p) for s, p in log if WATER in s]


def test_today_total_is_one_query_served_by_the_user_day_index(
    client, auth, migrated_session, make_user, sql_log
):
    user = make_user(4242)
    migrated_session.execute(
        text(
            "INSERT INTO app_user (telegram_id, is_member) "
            "SELECT 800000 + g, true FROM generate_series(1, 40) g"
        )
    )
    migrated_session.execute(
        text(
            "INSERT INTO water_log (user_id, season_id, occurred_at, amount_ml) "
            "SELECT u.id, s.id, s.starts_at + g * interval '5 hours', 250 "
            "FROM app_user u CROSS JOIN season s CROSS JOIN generate_series(1, 300) g "
            "WHERE s.year = 2026"
        )
    )
    migrated_session.execute(text("ANALYZE water_log"))
    assert user.id

    client.get("/water/today", headers=auth())
    sql_log.clear()
    assert client.get("/water/today", headers=auth()).status_code == 200
    (query,) = _water(sql_log)
    assert "sum(" in query[0]

    with _seqscan_off(migrated_session):
        nodes = _explain(migrated_session, *query)
    assert _indexes_used(nodes) == {"ix_water_log_user_local_date"}
    scan = next(n for n in nodes if "Index Name" in n)
    assert "user_id" in scan["Index Cond"] and "local_date" in scan["Index Cond"]


def test_a_drink_costs_one_aggregate_and_one_insert(client, auth, sql_log):
    client.get("/water/today", headers=auth())
    sql_log.clear()
    assert client.post("/water", headers=auth()).status_code == 201
    touched = [s.split()[0] for s, _ in sql_log if "water_log" in s]
    assert touched == ["SELECT", "INSERT"]
