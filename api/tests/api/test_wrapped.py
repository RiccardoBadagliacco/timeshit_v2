import json
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.db import get_session
from app.gamification import compute_xp, load_season_config
from app.gamification.engine import weight_of
from app.main import create_app
from app.models import PoopEntry, UserAchievement
from app.routes.deps_time import get_now
from app.services.recompute import recompute_user_season
from app.services.season_catalog import ensure_season_catalog
from app.services.seasons import season_by_year
from tests.api.arena_support import TELEGRAM_ID, assert_no_internals
from tests.api.conftest import DEC_14_2026, JAN_2_2027
from tests.auth.helpers import FakeChecker, make_settings

CFG = load_season_config(2026)
WRAPPED_KEYS = {
    "season",
    "partial",
    "user",
    "total",
    "kg",
    "bucket_share_pct",
    "xp",
    "level",
    "rank_title",
    "trophies_unlocked",
    "trophies_total",
    "top_trophy",
    "streak_max",
    "active_days",
    "busiest_day",
    "busiest_month",
    "busiest_hour",
    "favourites",
    "breakdown",
    "rank",
    "players",
    "podium_gap_kg",
    "beats_pct",
    "group",
}
NOTE = "SEGRETO-NOTA-123"
LAT, LNG = 45.464211, 9.191383


def wrapped(client, auth, query="", telegram_id=TELEGRAM_ID, **profile):
    response = client.get(f"/wrapped{query}", headers=auth(telegram_id, **profile))
    assert response.status_code == 200, response.text
    return response.json()


def utc(month, day, hour, minute=0, year=2026):
    return datetime(year, month, day, hour, minute, tzinfo=UTC)


def log_entries(session, user, specs, *, year=2026, now=DEC_14_2026):
    """Insert live entries and rebuild the user's stats and unlocks the way a write would."""
    season = season_by_year(session, year)
    ensure_season_catalog(session, season)
    rows = []
    for spec in specs:
        spec = {"consistency": "normale", "size": "media", "location": "casa", "shape": None} | spec
        entry = PoopEntry(
            user_id=user.id,
            season_id=season.id,
            xp_awarded=compute_xp(
                CFG, spec["consistency"], spec["size"], spec["location"], spec["shape"]
            ),
            weight_g=weight_of(CFG, spec["size"]),
            **spec,
        )
        session.add(entry)
        rows.append(entry)
    session.flush()
    recompute_user_season(session, user.id, season, now)
    return rows


def grant(session, user, code, year=2026, at=DEC_14_2026):
    season = season_by_year(session, year)
    ensure_season_catalog(session, season)
    session.add(
        UserAchievement(
            user_id=user.id, season_id=season.id, code=code, source="engine", unlocked_at=at
        )
    )
    session.flush()


@pytest.fixture
def me(make_user):
    return make_user(TELEGRAM_ID, username="mario", first_name="Mario")


MARIO_ENTRIES = [
    # 07:15 and 07:50 Rome (CET), 22:30 Rome, 07:20 Rome (CEST), 23:30 Rome on New Year's Eve.
    {"occurred_at": utc(3, 10, 6, 15), "shape": "serpente", "note": NOTE, "lat": LAT, "lng": LNG},
    {"occurred_at": utc(3, 10, 6, 50), "size": "boss", "shape": "serpente", "tags": ["x"]},
    {
        "occurred_at": utc(3, 11, 21, 30),
        "consistency": "morbida",
        "size": "boss",
        "location": "viaggio",
    },
    {"occurred_at": utc(7, 1, 5, 20), "size": "boss", "shape": "salsiccia"},
    {"occurred_at": utc(12, 31, 22, 30), "size": "piccola", "shape": "serpente"},
]


def test_requires_authentication(client):
    for url in ("/wrapped", "/wrapped?season=2026", "/wrapped?season=1"):
        response = client.get(url)
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "tma"


def test_non_members_are_403(migrated_session, clock, auth):
    app = create_app(make_settings(), membership_checker=FakeChecker(False))
    app.dependency_overrides[get_session] = lambda: migrated_session
    app.dependency_overrides[get_now] = clock
    assert TestClient(app).get("/wrapped", headers=auth()).status_code == 403


def test_zero_entries_is_a_complete_empty_recap(client, auth):
    response = client.get("/wrapped", headers=auth())
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {
        "season": 2026,
        "partial": True,
        "user": {"username": "mario", "first_name": "Mario", "photo_url": None},
        "total": 0,
        "kg": 0.0,
        "bucket_share_pct": None,
        "xp": 0,
        "level": 1,
        "rank_title": "Novizio del WC",
        "trophies_unlocked": 0,
        "trophies_total": 68,
        "top_trophy": None,
        "streak_max": 0,
        "active_days": 0,
        "busiest_day": None,
        "busiest_month": None,
        "busiest_hour": None,
        "favourites": {"consistency": None, "size": None, "shape": None, "location": None},
        "breakdown": {"consistency": [], "size": [], "shape": [], "location": []},
        "rank": None,
        "players": 0,
        "podium_gap_kg": None,
        "beats_pct": None,
        "group": {
            "players": 0,
            "total_kg": 0.0,
            "total_entries": 0,
            "avg_kg": 0.0,
            "avg_entries": 0.0,
        },
    }


def test_zero_entries_among_active_players_still_sees_the_group(client, auth, make_user, add_stats):
    other = make_user(7_700_001, username="other")
    add_stats(other, total=10, weight_g=1800, xp=100, streak_max=2)
    body = wrapped(client, auth)
    assert (body["rank"], body["beats_pct"], body["bucket_share_pct"]) == (None, None, None)
    assert body["group"] == {
        "players": 1,
        "total_kg": 1.8,
        "total_entries": 10,
        "avg_kg": 1.8,
        "avg_entries": 10.0,
    }


def test_a_full_year(client, auth, migrated_session, me, make_user, add_stats):
    log_entries(migrated_session, me, MARIO_ENTRIES)
    rich = make_user(7_700_001, username="rich", first_name="Rich")
    add_stats(rich, total=30, weight_g=5000, xp=300, streak_max=5)
    poor = make_user(7_700_002, username="poor", first_name="Poor")
    add_stats(poor, total=10, weight_g=1000, xp=100, streak_max=1)

    body = wrapped(client, auth)
    assert set(body) == WRAPPED_KEYS
    assert (body["season"], body["partial"]) == (2026, True)
    assert (body["total"], body["kg"], body["xp"], body["level"]) == (5, 1.35, 378, 4)
    assert body["rank_title"] == "Novizio del WC"
    assert (body["streak_max"], body["active_days"]) == (2, 4)
    assert body["busiest_day"] == {"date": "2026-03-10", "count": 2}
    assert body["busiest_month"] == {"month": 3, "count": 3}
    assert body["busiest_hour"] == {"hour": 7, "count": 3}

    favourites = body["favourites"]
    assert favourites["consistency"] == {
        "code": "normale",
        "label": "Normale",
        "emoji": CFG.consistency["normale"].emoji,
        "count": 4,
    }
    assert [favourites[d]["code"] for d in ("size", "shape", "location")] == [
        "boss",
        "serpente",
        "casa",
    ]
    breakdown = body["breakdown"]
    assert [(c["code"], c["count"]) for c in breakdown["size"]] == [
        ("boss", 3),
        ("media", 1),
        ("piccola", 1),
    ]
    assert [(c["code"], c["count"]) for c in breakdown["shape"]] == [
        ("serpente", 3),
        ("salsiccia", 1),
    ]
    assert [(c["code"], c["count"]) for c in breakdown["location"]] == [("casa", 4), ("viaggio", 1)]
    assert [(c["code"], c["count"]) for c in breakdown["consistency"]] == [
        ("normale", 4),
        ("morbida", 1),
    ]

    assert (body["rank"], body["players"], body["podium_gap_kg"]) == (2, 3, None)
    assert body["bucket_share_pct"] == 18.4
    assert body["beats_pct"] == {"kg": 50.0, "entries": 0.0, "xp": 100.0, "streak_max": 50.0}
    assert body["group"] == {
        "players": 3,
        "total_kg": 7.35,
        "total_entries": 45,
        "avg_kg": 2.45,
        "avg_entries": 15.0,
    }
    assert body["trophies_unlocked"] >= 2
    assert body["trophies_total"] == 68


def test_podium_gap_uses_the_third_place(client, auth, migrated_session, me, make_user, add_stats):
    for n, grams in enumerate((9000, 8000, 7000), 1):
        add_stats(make_user(7_800_000 + n, username=f"p{n}"), total=n, weight_g=grams, xp=n)
    log_entries(migrated_session, me, MARIO_ENTRIES[:2])
    body = wrapped(client, auth)
    assert (body["rank"], body["podium_gap_kg"]) == (4, 6.47)


def test_timezone_edge_new_years_eve_belongs_to_the_season_it_was_logged_in(
    client, auth, clock, me
):
    # 23:30 Rome on Dec 31 is 22:30 UTC: still 2026 and still that local day.
    clock.now = utc(12, 31, 22, 30)
    assert (
        client.post(
            "/entries",
            headers=auth(),
            json={"consistency": "normale", "size": "media", "location": "casa"},
        ).status_code
        == 201
    )
    # 00:30 Rome on Jan 1 is 23:30 UTC: already 2027.
    clock.now = utc(12, 31, 23, 30)
    assert (
        client.post(
            "/entries",
            headers=auth(),
            json={"consistency": "normale", "size": "media", "location": "casa"},
        ).status_code
        == 201
    )

    old = wrapped(client, auth, "?season=2026")
    assert (old["season"], old["total"], old["active_days"], old["partial"]) == (2026, 1, 1, False)
    assert old["busiest_day"] == {"date": "2026-12-31", "count": 1}
    assert old["busiest_month"] == {"month": 12, "count": 1}
    assert old["busiest_hour"] == {"hour": 23, "count": 1}

    new = wrapped(client, auth)
    assert (new["season"], new["total"], new["partial"]) == (2027, 1, True)
    assert new["busiest_day"] == {"date": "2027-01-01", "count": 1}
    assert new["busiest_month"] == {"month": 1, "count": 1}
    assert new["busiest_hour"] == {"hour": 0, "count": 1}


def test_busiest_ties_resolve_to_the_earliest(client, auth, migrated_session, me):
    log_entries(
        migrated_session,
        me,
        [
            {"occurred_at": utc(5, 20, 11, 0)},
            {"occurred_at": utc(4, 2, 16, 0)},
            {"occurred_at": utc(6, 9, 9, 0)},
        ],
    )
    body = wrapped(client, auth)
    assert body["busiest_day"] == {"date": "2026-04-02", "count": 1}
    assert body["busiest_month"] == {"month": 4, "count": 1}
    # Rome local hours are 13 (CEST), 18 and 11: all tied, the earliest wins.
    assert body["busiest_hour"] == {"hour": 11, "count": 1}


def test_deleted_entries_do_not_count(client, auth, migrated_session, me):
    rows = log_entries(migrated_session, me, MARIO_ENTRIES[:3])
    rows[2].deleted_at = DEC_14_2026
    rows[2].deleted_by = "user"
    migrated_session.flush()
    recompute_user_season(
        migrated_session, me.id, season_by_year(migrated_session, 2026), DEC_14_2026
    )
    body = wrapped(client, auth)
    assert (body["total"], body["active_days"], body["streak_max"]) == (2, 1, 1)
    assert body["busiest_hour"] == {"hour": 7, "count": 2}
    assert [c["code"] for c in body["breakdown"]["location"]] == ["casa"]


def test_archived_season_is_final_and_current_one_is_partial(
    client, auth, clock, migrated_session, me
):
    log_entries(migrated_session, me, MARIO_ENTRIES)
    assert wrapped(client, auth)["partial"] is True
    assert wrapped(client, auth, "?season=2027")["partial"] is True
    clock.now = JAN_2_2027
    archived = wrapped(client, auth, "?season=2026")
    assert (archived["partial"], archived["total"], archived["kg"]) == (False, 5, 1.35)
    current = wrapped(client, auth)
    assert (current["season"], current["partial"], current["total"]) == (2027, True, 0)


def test_unknown_season_is_404_and_bounds_are_422(client, auth):
    assert client.get("/wrapped?season=2031", headers=auth()).json() == {
        "detail": "season_not_found"
    }
    for value in ("1999", "2101", "x", ""):
        assert client.get(f"/wrapped?season={value}", headers=auth()).status_code == 422
    operation = client.app.openapi()["paths"]["/wrapped"]["get"]
    (param,) = [p for p in operation["parameters"] if p["name"] == "season"]
    bounds = {
        b["minimum"]: b["maximum"] for b in param["schema"]["anyOf"] if b.get("type") == "integer"
    }
    assert bounds == {2000: 2100}


def test_top_trophy_is_the_rarest_one(client, auth, migrated_session, me, make_user, add_stats):
    other = make_user(7_900_001, username="other")
    add_stats(me, total=5, weight_g=900, xp=50)
    add_stats(other, total=5, weight_g=900, xp=50)
    for code in ("first", "five"):
        grant(migrated_session, me, code)
    grant(migrated_session, other, "first")
    body = wrapped(client, auth)
    top = body["top_trophy"]
    assert (top["code"], top["unlocked_by_pct"], top["title"]) == ("five", 50.0, "Cinque e Via!")
    assert set(top) == {"code", "title", "emoji", "description", "unlocked_at", "unlocked_by_pct"}
    assert top["unlocked_at"] == "2026-12-14T12:00:00Z"
    assert (body["trophies_unlocked"], body["trophies_total"]) == (2, 68)


def test_archived_season_rarity_counts_former_members(
    client, auth, clock, migrated_session, me, make_user, add_stats
):
    former = make_user(7_900_002, username="former")
    former.is_member = False
    other = make_user(7_900_003, username="other")
    for user in (me, former, other):
        add_stats(user, total=5, weight_g=900, xp=50)
    grant(migrated_session, me, "first")
    grant(migrated_session, former, "first")
    clock.now = JAN_2_2027
    top = wrapped(client, auth, "?season=2026")["top_trophy"]
    assert (top["code"], top["unlocked_by_pct"]) == ("first", 66.7)
    clock.now = DEC_14_2026
    assert wrapped(client, auth, "?season=2026")["top_trophy"]["unlocked_by_pct"] == 50.0


def test_equally_rare_trophies_prefer_the_harder_one(
    client, auth, migrated_session, me, make_user, add_stats
):
    other = make_user(7_900_001, username="other")
    add_stats(me, total=5, weight_g=900, xp=50)
    add_stats(other, total=5, weight_g=900, xp=50)
    for user in (me, other):
        for code in ("first", "five", "ten"):
            grant(migrated_session, user, code)
    assert wrapped(client, auth)["top_trophy"]["code"] == "ten"


def test_group_fields_are_aggregates_and_nothing_private_leaks(
    client, auth, migrated_session, me, make_user, add_stats
):
    users = [me]
    for n in range(1, 4):
        other = make_user(7_950_000 + n, username=f"secret{n}", first_name=f"Nome{n}")
        add_stats(other, total=10 * n, weight_g=1000 * n, xp=100 * n, streak_max=n)
        users.append(other)
    log_entries(migrated_session, me, MARIO_ENTRIES)
    body = wrapped(client, auth)
    raw = json.dumps(body)
    assert_no_internals(body, telegram_ids=[u.telegram_id for u in users])
    for secret in (NOTE, str(LAT), str(LNG), "secret1", "Nome2"):
        assert secret not in raw
    assert set(body["group"]) == {"players", "total_kg", "total_entries", "avg_kg", "avg_entries"}
    assert set(body["beats_pct"]) == {"kg", "entries", "xp", "streak_max"}
    assert body["user"] == {"username": "mario", "first_name": "Mario", "photo_url": None}


def test_wrapped_is_personal(client, auth, migrated_session, me, make_user):
    friend = make_user(7_960_001, username="friend", first_name="Friend")
    log_entries(migrated_session, me, MARIO_ENTRIES)
    log_entries(migrated_session, friend, [{"occurred_at": utc(2, 2, 12, 0), "size": "boss"}])
    mine = wrapped(client, auth)
    theirs = wrapped(client, auth, telegram_id=7_960_001, username="friend", first_name="Friend")
    assert (mine["total"], theirs["total"]) == (5, 1)
    assert theirs["busiest_day"] == {"date": "2026-02-02", "count": 1}
    assert (mine["rank"], theirs["rank"]) == (1, 2)
    assert theirs["user"]["username"] == "friend"
    assert mine["busiest_day"]["date"] == "2026-03-10"
