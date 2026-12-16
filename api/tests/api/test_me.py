from datetime import UTC, datetime

import pytest

from app.models import AchievementDef, Season, UserAchievement
from app.services.season_catalog import ensure_season_catalog
from app.services.seasons import season_by_year
from tests.api.conftest import DEC_14_2026, JAN_2_2027

ME_KEYS = {
    "user",
    "season",
    "level",
    "xp",
    "xp_in_level",
    "xp_for_next",
    "total",
    "today",
    "weight_g",
    "streak_cur",
    "streak_max",
    "last_at",
    "is_writable",
    "rank_title",
    "achievements_unlocked",
    "achievements_total",
    "is_admin",
}
ROME_PROFILE = {"username": "mario", "first_name": "Mario", "photo_url": "https://t.me/i/u.jpg"}


def test_no_stats_means_zeros_and_exact_shape(client, auth):
    response = client.get("/me", headers=auth(photo_url=ROME_PROFILE["photo_url"]))
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {
        "user": ROME_PROFILE,
        "season": 2026,
        "level": 1,
        "xp": 0,
        "xp_in_level": 0,
        "xp_for_next": 100,
        "total": 0,
        "today": 0,
        "weight_g": 0,
        "streak_cur": 0,
        "streak_max": 0,
        "last_at": None,
        "is_writable": True,
        "rank_title": "Novizio del WC",
        "achievements_unlocked": 0,
        "achievements_total": 68,
        "is_admin": False,
    }


def test_hud_reads_stats_and_level_from_season_curve(client, auth, make_user, add_stats):
    user = make_user(4242)
    last_at = datetime(2026, 12, 13, 8, 30, tzinfo=UTC)
    add_stats(user, total=42, xp=250, weight_g=7560, streak_cur=3, streak_max=9, last_at=last_at)
    body = client.get("/me", headers=auth()).json()
    assert set(body) == ME_KEYS
    assert (body["level"], body["xp"], body["xp_in_level"], body["xp_for_next"]) == (
        3,
        250,
        50,
        100,
    )
    assert (body["total"], body["weight_g"], body["streak_cur"], body["streak_max"]) == (
        42,
        7560,
        3,
        9,
    )
    assert body["last_at"] == "2026-12-13T08:30:00Z"


@pytest.mark.parametrize(
    ("now", "year"),
    [(DEC_14_2026, 2026), (JAN_2_2027, 2027), (datetime(2026, 12, 31, 23, 0, tzinfo=UTC), 2027)],
)
def test_default_season_is_the_one_covering_the_date(client, auth, clock, now, year):
    clock.now = now
    body = client.get("/me", headers=auth()).json()
    assert (body["season"], body["is_writable"]) == (year, True)


def test_explicit_past_season(client, auth, clock, make_user, add_stats, add_entry):
    user = make_user(4242)
    add_stats(user, 2026, total=5, xp=130)
    add_stats(user, 2027, total=1, xp=10)
    add_entry(user, datetime(2026, 12, 31, 20, 0, tzinfo=UTC), year=2026)
    clock.now = JAN_2_2027
    past = client.get("/me?season=2026", headers=auth()).json()
    assert (past["season"], past["total"], past["xp"], past["level"]) == (2026, 5, 130, 2)
    assert (past["is_writable"], past["today"]) == (False, 0)
    now = client.get("/me", headers=auth()).json()
    assert (now["season"], now["total"], now["xp"]) == (2027, 1, 10)
    assert client.get("/me?season=2027", headers=auth()).json() == now


def test_future_season_is_readable_and_not_writable(client, auth):
    body = client.get("/me?season=2027", headers=auth()).json()
    assert (body["season"], body["is_writable"], body["total"], body["today"]) == (
        2027,
        False,
        0,
        0,
    )


def test_users_never_see_each_others_stats(client, auth, make_user, add_stats, add_entry):
    alice, bob = make_user(1001, first_name="Alice"), make_user(1002, first_name="Bob")
    add_stats(alice, total=11, xp=111, weight_g=1000, streak_cur=1, streak_max=2)
    add_stats(bob, total=22, xp=222, weight_g=2000, streak_cur=4, streak_max=5)
    add_entry(alice, DEC_14_2026)
    add_entry(bob, DEC_14_2026)
    add_entry(bob, datetime(2026, 12, 14, 9, 0, tzinfo=UTC))

    a = client.get("/me", headers=auth(1001, first_name="Alice", username="alice")).json()
    b = client.get("/me", headers=auth(1002, first_name="Bob", username="bob")).json()
    assert (a["user"]["username"], a["total"], a["xp"], a["today"]) == ("alice", 11, 111, 1)
    assert (b["user"]["username"], b["total"], b["xp"], b["today"]) == ("bob", 22, 222, 2)

    spoofed = client.get(
        f"/me?user_id={bob.id}&telegram_id=1002&id={bob.id}",
        headers={**auth(1001, first_name="Alice", username="alice"), "X-Telegram-Id": "1002"},
    ).json()
    assert spoofed == a


def test_today_counts_only_my_live_entries_of_the_rome_day(
    client, auth, clock, make_user, add_entry
):
    me, other = make_user(4242), make_user(9999)
    clock.now = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
    add_entry(me, datetime(2026, 12, 13, 22, 59, tzinfo=UTC))
    add_entry(me, datetime(2026, 12, 13, 23, 0, tzinfo=UTC))
    add_entry(me, datetime(2026, 12, 14, 8, 0, tzinfo=UTC))
    add_entry(me, datetime(2026, 12, 14, 22, 59, tzinfo=UTC))
    add_entry(me, datetime(2026, 12, 14, 23, 0, tzinfo=UTC))
    add_entry(me, datetime(2026, 12, 14, 9, 0, tzinfo=UTC), deleted=True)
    add_entry(me, datetime(2026, 12, 14, 9, 0, tzinfo=UTC), year=2027)
    add_entry(other, datetime(2026, 12, 14, 9, 0, tzinfo=UTC))
    assert client.get("/me", headers=auth()).json()["today"] == 3


def test_today_follows_rome_midnight_not_utc(client, auth, clock, make_user, add_entry):
    user = make_user(4242)
    add_entry(user, datetime(2026, 12, 14, 22, 30, tzinfo=UTC))
    clock.now = datetime(2026, 12, 14, 22, 45, tzinfo=UTC)
    assert client.get("/me", headers=auth()).json()["today"] == 1
    clock.now = datetime(2026, 12, 14, 23, 15, tzinfo=UTC)
    assert client.get("/me", headers=auth()).json()["today"] == 0


def test_today_on_a_23_hour_dst_day(client, auth, clock, make_user, add_entry):
    user = make_user(4242)
    add_entry(user, datetime(2027, 3, 27, 22, 59, tzinfo=UTC), year=2027)
    add_entry(user, datetime(2027, 3, 27, 23, 0, tzinfo=UTC), year=2027)
    add_entry(user, datetime(2027, 3, 28, 21, 59, tzinfo=UTC), year=2027)
    add_entry(user, datetime(2027, 3, 28, 22, 0, tzinfo=UTC), year=2027)
    clock.now = datetime(2027, 3, 28, 12, 0, tzinfo=UTC)
    assert client.get("/me", headers=auth()).json()["today"] == 2


def test_unknown_season_is_404(client, auth):
    for year in (2025, 2099):
        response = client.get(f"/me?season={year}", headers=auth())
        assert (response.status_code, response.json()) == (404, {"detail": "season_not_found"})


def test_season_without_config_is_404_not_500(client, auth, migrated_session):
    migrated_session.add(
        Season(
            year=2028,
            starts_at=datetime(2027, 12, 31, 23, tzinfo=UTC),
            ends_at=datetime(2028, 12, 31, 23, tzinfo=UTC),
            status="archived",
        )
    )
    migrated_session.flush()
    response = client.get("/me?season=2028", headers=auth())
    assert (response.status_code, response.json()) == (404, {"detail": "season_not_found"})


def test_no_season_for_today_is_404(client, auth, clock):
    clock.now = datetime(2030, 6, 1, tzinfo=UTC)
    assert client.get("/me", headers=auth()).status_code == 404


@pytest.mark.parametrize("value", ["1999", "2101", "-1", "0", "abc", "20.5", ""])
def test_season_out_of_range_or_malformed_is_422(client, auth, value):
    assert client.get(f"/me?season={value}", headers=auth()).status_code == 422


def test_bounds_of_season_range_are_accepted(client, auth):
    assert client.get("/me?season=2000", headers=auth()).status_code == 404
    assert client.get("/me?season=2100", headers=auth()).status_code == 404


def test_requires_auth_before_validation(client):
    for url in ("/me", "/me?season=1", "/me?season=2026"):
        response = client.get(url)
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "tma"


def test_whoami_route_still_served(client, auth):
    assert client.get("/me/whoami", headers=auth()).status_code == 200


@pytest.mark.parametrize(
    ("xp", "level", "title"),
    [
        (0, 1, "Novizio del WC"),
        (399, 4, "Novizio del WC"),
        (400, 5, "Apprendista Scarico"),
        (9_900, 100, "Poop Master"),
        (15_100, 152, "Poop Master"),
        (19_900, 200, "Imperatore del Trono"),
    ],
)
def test_rank_title_follows_the_level(client, auth, make_user, add_stats, xp, level, title):
    add_stats(make_user(4242), total=1, xp=xp)
    body = client.get("/me", headers=auth()).json()
    assert (body["level"], body["rank_title"]) == (level, title)


def _unlock(session, user, code, year=2026):
    season = season_by_year(session, year)
    ensure_season_catalog(session, season)
    session.add(UserAchievement(user_id=user.id, season_id=season.id, code=code, source="engine"))
    session.flush()


def test_trophy_counts_are_the_callers_and_the_seasons(client, auth, make_user, migrated_session):
    me, other = make_user(4242), make_user(9999)
    for code in ("first", "five", "streak_3"):
        _unlock(migrated_session, me, code)
    _unlock(migrated_session, me, "first", year=2027)
    _unlock(migrated_session, other, "first")
    _unlock(migrated_session, other, "ten")
    body = client.get("/me", headers=auth()).json()
    assert (body["achievements_unlocked"], body["achievements_total"]) == (3, 68)
    body = client.get("/me?season=2027", headers=auth()).json()
    assert (body["achievements_unlocked"], body["achievements_total"]) == (1, 68)


def test_trophy_count_ignores_codes_the_season_no_longer_defines(
    client, auth, make_user, migrated_session
):
    me = make_user(4242)
    _unlock(migrated_session, me, "first")
    season = season_by_year(migrated_session, 2026)
    migrated_session.add(
        AchievementDef(season_id=season.id, code="retired", title="x", condition={"type": "x"})
    )
    migrated_session.flush()
    migrated_session.add(
        UserAchievement(user_id=me.id, season_id=season.id, code="retired", source="legacy")
    )
    migrated_session.flush()
    assert client.get("/me", headers=auth()).json()["achievements_unlocked"] == 1


def test_trophy_count_matches_the_trophies_screen(client, auth, make_user, migrated_session):
    me = make_user(4242)
    for code in ("first", "five", "holiday_natale"):
        _unlock(migrated_session, me, code)
    summary = client.get("/achievements", headers=auth()).json()["summary"]
    me_body = client.get("/me", headers=auth()).json()
    assert (me_body["achievements_unlocked"], me_body["achievements_total"]) == (
        summary["unlocked"],
        summary["total"],
    )
