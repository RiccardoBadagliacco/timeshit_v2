import json
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.db import get_session
from app.gamification import load_season_config
from app.gamification.trophies import SECRET_DESCRIPTION, SECRET_EMOJI, SECRET_TITLE
from app.main import create_app
from app.models import AchievementDef, AppUser, Season, UserAchievement, UserSeasonStats
from app.routes.deps_time import get_now
from app.services.season_catalog import ensure_season_catalog
from app.services.seasons import season_by_year
from tests.api.conftest import DEC_14_2026, JAN_2_2027
from tests.auth.helpers import FakeChecker, make_settings

CFG = load_season_config(2026)
HIDDEN = [a for a in CFG.achievements if a.hidden]
ITEM_KEYS = {
    "code",
    "category",
    "title",
    "emoji",
    "description",
    "hidden",
    "supported",
    "unlocked",
    "unlocked_at",
    "source",
    "progress",
    "unlocked_by_pct",
}
BODY = {"consistency": "normale", "size": "media", "location": "casa"}


def log(client, auth, telegram_id=4242, **extra):
    response = client.post("/entries", json={**BODY, **extra}, headers=auth(telegram_id))
    assert response.status_code == 201, response.text
    return response.json()


def trophies(client, auth, telegram_id=4242, query=""):
    response = client.get(f"/achievements{query}", headers=auth(telegram_id))
    assert response.status_code == 200, response.text
    return response.json()


def by_code(body):
    return {a["code"]: a for a in body["achievements"]}


def grant(session, user, code, *, source="engine", year=2026, at=DEC_14_2026):
    season = season_by_year(session, year)
    ensure_season_catalog(session, season)
    session.add(
        UserAchievement(
            user_id=user.id, season_id=season.id, code=code, source=source, unlocked_at=at
        )
    )
    session.flush()


def test_requires_authentication(client):
    for url in ("/achievements", "/achievements?season=2026", "/achievements?season=1"):
        response = client.get(url)
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "tma"


def test_non_members_are_403(migrated_session, clock, auth):
    app = create_app(make_settings(), membership_checker=FakeChecker(False))
    app.dependency_overrides[get_session] = lambda: migrated_session
    app.dependency_overrides[get_now] = clock
    assert TestClient(app).get("/achievements", headers=auth()).status_code == 403


def test_fresh_player_sees_the_whole_season_locked(client, auth):
    response = client.get("/achievements", headers=auth())
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert set(body) == {"season", "summary", "achievements", "targets"}
    assert body["season"] == 2026
    assert body["summary"] == {"unlocked": 0, "total": len(CFG.achievements)}
    assert len(body["achievements"]) == len(CFG.achievements) == 68
    assert all(set(a) == ITEM_KEYS for a in body["achievements"])
    assert not any(a["unlocked"] for a in body["achievements"])
    assert all(a["unlocked_at"] is None and a["source"] is None for a in body["achievements"])
    assert all(a["unlocked_by_pct"] is None for a in body["achievements"])


def test_items_follow_the_season_order_and_visible_fields_mirror_the_config(client, auth):
    items = trophies(client, auth)["achievements"]
    visible = [a for a in items if not a["hidden"]]
    expected = [a for a in sorted(CFG.achievements, key=lambda a: a.sort) if not a.hidden]
    assert [a["code"] for a in visible] == [a.code for a in expected]
    for got, want in zip(visible, expected, strict=True):
        assert (got["title"], got["emoji"], got["description"]) == (
            want.title,
            want.emoji,
            want.description,
        )
    sorted_all = sorted(CFG.achievements, key=lambda a: a.sort)
    assert [a["hidden"] for a in items] == [a.hidden for a in sorted_all]


def test_logging_unlocks_and_moves_the_counters(client, auth):
    created = log(client, auth)
    body = trophies(client, auth)
    items = by_code(body)
    assert items["first"]["unlocked"] is True
    assert items["first"]["source"] == "engine"
    assert items["first"]["unlocked_at"].startswith("2026-12-14T12:00:00")
    assert items["first"]["progress"] == {"current": 1, "target": 1, "label": "Log totali"}
    assert items["five"]["unlocked"] is False
    assert items["five"]["progress"] == {"current": 1, "target": 5, "label": "Log totali"}
    assert items["soft_cloud"]["progress"] == {"current": 1, "target": 10, "label": "Normale"}
    assert body["summary"]["unlocked"] == len(created["new_unlocks"])
    assert body["summary"]["unlocked"] == sum(a["unlocked"] for a in body["achievements"])


def test_yes_no_and_unsupported_achievements_have_no_counter(client, auth):
    items = by_code(trophies(client, auth))
    for code in ("night_owl", "speedrun_double", "geo_world", "geo_far_20km"):
        assert items[code]["progress"] is None
    assert items["geo_world"]["supported"] is False
    assert items["geo_far_20km"]["supported"] is False
    assert items["night_owl"]["supported"] is True


def test_categories(client, auth):
    items = by_code(trophies(client, auth))
    assert items["first"]["category"] == "totals"
    assert items["xl_god"]["category"] == "size"
    assert items["streak_3"]["category"] == "streak"
    assert items["night_owl"]["category"] == "time"
    assert items["geo_new_5"]["category"] == "geo"


def test_multiday_progress_comes_from_the_engine(client, auth, clock):
    for day in range(3):
        clock.now = DEC_14_2026 - timedelta(days=2 - day)
        log(client, auth)
    clock.now = DEC_14_2026
    items = by_code(trophies(client, auth))
    assert items["streak_3"]["unlocked"] is True
    assert items["streak_7"]["progress"] == {"current": 3, "target": 7, "label": "Streak di giorni"}
    assert items["five"]["progress"]["current"] == 3


def test_targets_are_the_closest_locked_visible_ones(client, auth, clock):
    for minutes in range(4):
        clock.now = DEC_14_2026 + timedelta(hours=minutes)
        log(client, auth)
    body = trophies(client, auth)
    items = by_code(body)
    targets = body["targets"]
    assert len(targets) == 3
    assert targets[0]["code"] == "five"
    assert targets[0]["progress"] == {"current": 4, "target": 5, "label": "Log totali"}
    assert set(targets[0]) == {"code", "title", "emoji", "description", "category", "progress"}
    ratios = [t["progress"]["current"] / t["progress"]["target"] for t in targets]
    assert ratios == sorted(ratios, reverse=True)
    for target in targets:
        item = items[target["code"]]
        assert item["unlocked"] is False and item["hidden"] is False
        assert target["progress"] == item["progress"]
        assert (target["title"], target["description"]) == (item["title"], item["description"])


def test_new_players_get_the_easiest_goals_as_targets(client, auth):
    targets = trophies(client, auth)["targets"]
    assert targets[0]["code"] == "first"
    assert len(targets) == 3


def test_hidden_locked_achievements_leak_nothing(client, auth):
    raw = client.get("/achievements", headers=auth()).text
    items = [a for a in json.loads(raw)["achievements"] if a["hidden"]]
    assert len(items) == len(HIDDEN) == 12
    for ach in HIDDEN:
        for secret in (ach.code, ach.title, ach.description, str(ach.condition.date), ach.emoji):
            assert secret not in raw
        assert ach.condition.holiday not in raw
    for item in items:
        assert item["title"] == SECRET_TITLE
        assert item["description"] == SECRET_DESCRIPTION
        assert item["emoji"] == SECRET_EMOJI
        assert item["category"] == "secret"
        assert item["progress"] is None
        assert item["unlocked_by_pct"] is None
        assert (item["unlocked"], item["unlocked_at"], item["source"]) == (False, None, None)
        assert item["code"].startswith("secret_")
    assert len({i["code"] for i in items}) == len(items)


def test_hidden_placeholders_keep_their_slot_when_a_neighbour_unlocks(client, auth, clock):
    before = [a["code"] for a in trophies(client, auth)["achievements"] if a["hidden"]]
    clock.now = datetime(2026, 12, 25, 10, 0, tzinfo=UTC)
    log(client, auth)
    after = trophies(client, auth)["achievements"]
    natale_slot = sorted(HIDDEN, key=lambda a: a.sort).index(CFG.achievement("holiday_natale")) + 1
    still_secret = [a["code"] for a in after if a["hidden"] and not a["unlocked"]]
    assert len(still_secret) == len(HIDDEN) - 1
    assert still_secret == [code for code in before if code != f"secret_{natale_slot}"]


def test_masked_trophies_come_last_in_slot_order(client, auth, clock):
    clock.now = datetime(2026, 12, 25, 10, 0, tzinfo=UTC)
    log(client, auth)
    items = trophies(client, auth)["achievements"]
    masked = [a["hidden"] and not a["unlocked"] for a in items]
    first_masked = masked.index(True)
    assert all(masked[first_masked:])
    assert not any(masked[:first_masked])
    slots = {a.code: n for n, a in enumerate(sorted(HIDDEN, key=lambda a: a.sort), 1)}
    assert [a["code"] for a in items[first_masked:]] == [
        f"secret_{n}" for code, n in slots.items() if code != "holiday_natale"
    ]
    revealed = {a["code"] for a in items[:first_masked]}
    assert [a["code"] for a in items[:first_masked]] == [
        a.code for a in sorted(CFG.achievements, key=lambda a: a.sort) if a.code in revealed
    ]
    assert "holiday_natale" in revealed


def test_hidden_unlocked_achievement_is_revealed_to_its_owner(client, auth, clock):
    clock.now = datetime(2026, 12, 25, 10, 0, tzinfo=UTC)
    log(client, auth)
    body = trophies(client, auth)
    natale = by_code(body)["holiday_natale"]
    ach = CFG.achievement("holiday_natale")
    assert (natale["title"], natale["description"], natale["emoji"]) == (
        ach.title,
        ach.description,
        ach.emoji,
    )
    assert (natale["unlocked"], natale["hidden"], natale["category"]) == (True, True, "special")
    assert natale["progress"] is None
    assert natale["unlocked_at"] is not None
    assert "holiday_santo_stefano" not in json.dumps(body)


def test_hidden_achievements_never_become_targets(client, auth):
    codes = {t["code"] for t in trophies(client, auth)["targets"]}
    assert not codes & {a.code for a in HIDDEN}


def test_a_legacy_unlock_shows_complete_without_entries(client, auth, make_user, migrated_session):
    user = make_user(4242)
    grant(migrated_session, user, "hundred_100", source="legacy")
    body = trophies(client, auth)
    item = by_code(body)["hundred_100"]
    assert (item["unlocked"], item["source"]) == (True, "legacy")
    assert item["progress"] == {"current": 100, "target": 100, "label": "Log totali"}
    assert body["summary"]["unlocked"] == 1
    assert "hundred_100" not in {t["code"] for t in body["targets"]}


def test_unlocks_of_codes_missing_from_the_config_are_not_counted(
    client, auth, make_user, migrated_session
):
    user = make_user(4242)
    grant(migrated_session, user, "first")
    season = season_by_year(migrated_session, 2026)
    migrated_session.add(
        AchievementDef(
            season_id=season.id, code="retired", title="Old", condition={"type": "total_poops"}
        )
    )
    migrated_session.flush()
    migrated_session.add(
        UserAchievement(user_id=user.id, season_id=season.id, code="retired", source="legacy")
    )
    migrated_session.flush()
    body = trophies(client, auth)
    assert body["summary"] == {"unlocked": 1, "total": 68}
    assert "retired" not in json.dumps(body)


def test_rarity_is_the_share_of_active_players_who_unlocked(client, auth, clock):
    log(client, auth, 1001)
    log(client, auth, 2002)
    log(client, auth, 1001)
    items = by_code(trophies(client, auth, 2002))
    assert items["first"]["unlocked_by_pct"] == 100.0
    assert items["five"]["unlocked_by_pct"] == 0.0
    assert items["speedrun_double"]["unlocked_by_pct"] == 50.0
    assert items["speedrun_double"]["unlocked"] is False


def test_rarity_ignores_inactive_and_non_member_players(
    client, auth, make_user, migrated_session
):
    me = make_user(4242)
    inactive = make_user(5001)
    outsider = AppUser(telegram_id=5002, is_member=False)
    migrated_session.add(outsider)
    migrated_session.flush()
    season = season_by_year(migrated_session, 2026)
    migrated_session.add_all(
        UserSeasonStats(user_id=u.id, season_id=season.id, total=n)
        for u, n in ((me, 1), (inactive, 0), (outsider, 3))
    )
    for user in (me, inactive, outsider):
        grant(migrated_session, user, "first")
    items = by_code(trophies(client, auth))
    assert items["first"]["unlocked_by_pct"] == 100.0


def test_rarity_of_an_archived_season_counts_former_members(
    client, auth, clock, make_user, migrated_session
):
    me = make_user(4242)
    former = make_user(5003)
    former.is_member = False
    season = season_by_year(migrated_session, 2026)
    migrated_session.add_all(
        UserSeasonStats(user_id=u.id, season_id=season.id, total=1) for u in (me, former)
    )
    grant(migrated_session, former, "first")
    grant(migrated_session, me, "five")
    clock.now = JAN_2_2027
    archived = by_code(trophies(client, auth, query="?season=2026"))
    assert archived["first"]["unlocked_by_pct"] == 50.0
    assert archived["five"]["unlocked_by_pct"] == 50.0
    clock.now = DEC_14_2026
    running = by_code(trophies(client, auth, query="?season=2026"))
    assert running["first"]["unlocked_by_pct"] == 0.0
    assert running["five"]["unlocked_by_pct"] == 100.0


def test_rarity_is_rounded_to_one_decimal(client, auth, make_user, migrated_session):
    season = season_by_year(migrated_session, 2026)
    users = [make_user(6000 + i) for i in range(3)]
    migrated_session.add_all(
        UserSeasonStats(user_id=u.id, season_id=season.id, total=1) for u in users
    )
    grant(migrated_session, users[0], "first")
    migrated_session.flush()
    items = by_code(trophies(client, auth, 6000))
    assert items["first"]["unlocked_by_pct"] == 33.3


def test_players_only_see_their_own_unlocks(client, auth, make_user, migrated_session):
    alice = make_user(1001)
    make_user(2002)
    grant(migrated_session, alice, "first")
    a = trophies(client, auth, 1001)
    b = trophies(client, auth, 2002)
    assert a["summary"]["unlocked"] == 1 and by_code(a)["first"]["unlocked"] is True
    assert b["summary"]["unlocked"] == 0 and by_code(b)["first"]["unlocked"] is False
    spoofed = client.get(
        f"/achievements?user_id={alice.id}&telegram_id=1001",
        headers={**auth(2002), "X-Telegram-Id": "1001"},
    ).json()
    assert spoofed == b


def test_past_season_is_readable_and_uses_that_seasons_config(
    client, auth, clock, make_user, migrated_session, add_entry
):
    user = make_user(4242)
    grant(migrated_session, user, "first")
    add_entry(user, datetime(2026, 12, 20, 9, 0, tzinfo=UTC))
    clock.now = JAN_2_2027
    past = trophies(client, auth, query="?season=2026")
    assert past["season"] == 2026
    assert by_code(past)["first"]["unlocked"] is True
    assert by_code(past)["five"]["progress"]["current"] == 1
    now = trophies(client, auth)
    assert now["season"] == 2027
    assert by_code(now)["first"]["unlocked"] is False
    assert trophies(client, auth, query="?season=2027") == now


def test_future_season_without_catalog_rows_still_lists_everything(client, auth):
    body = trophies(client, auth, query="?season=2027")
    assert body["summary"] == {"unlocked": 0, "total": len(load_season_config(2027).achievements)}
    holiday = next(a for a in HIDDEN if a.code == "holiday_pasqua")
    assert holiday.title not in json.dumps(body)


def test_unknown_season_is_404(client, auth):
    for year in (2025, 2099):
        response = client.get(f"/achievements?season={year}", headers=auth())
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
    response = client.get("/achievements?season=2028", headers=auth())
    assert (response.status_code, response.json()) == (404, {"detail": "season_not_found"})


def test_no_season_for_today_is_404(client, auth, clock):
    clock.now = datetime(2030, 6, 1, tzinfo=UTC)
    assert client.get("/achievements", headers=auth()).status_code == 404


@pytest.mark.parametrize("value", ["1999", "2101", "-1", "abc", ""])
def test_bad_season_is_422(client, auth, value):
    assert client.get(f"/achievements?season={value}", headers=auth()).status_code == 422


def test_reading_writes_nothing(client, auth, migrated_session):
    before = migrated_session.scalar(select(func.count()).select_from(UserAchievement))
    trophies(client, auth)
    trophies(client, auth, query="?season=2027")
    assert migrated_session.scalar(select(func.count()).select_from(UserAchievement)) == before
