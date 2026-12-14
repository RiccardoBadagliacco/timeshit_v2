import datetime as dt

import pytest
from sqlalchemy import Engine, select, text
from sqlalchemy.orm import Session

from app.gamification import load_season_config
from app.models import AchievementDef, AppUser, PoopEntry, Season, UserAchievement, UserSeasonStats
from app.porting import PortReport, port_legacy

NOW = dt.datetime(2026, 12, 14, 12, 0, tzinfo=dt.UTC)
UTC = dt.UTC


def naive(y: int, m: int, d: int, h: int = 9, mi: int = 0) -> dt.datetime:
    return dt.datetime(y, m, d, h, mi)


def run(legacy_engine: Engine, target: Session, now: dt.datetime = NOW) -> PortReport:
    report = port_legacy(legacy_engine, target, now=now)
    target.flush()
    target.expire_all()
    return report


def entries(target: Session) -> list[PoopEntry]:
    return list(target.scalars(select(PoopEntry).order_by(PoopEntry.legacy_id)))


def season_id(target: Session, year: int) -> int:
    return target.scalar(select(Season.id).where(Season.year == year))


def unlocks(target: Session, source: str | None = None) -> dict[str, str]:
    q = select(UserAchievement)
    if source:
        q = q.where(UserAchievement.source == source)
    return {ua.code: ua.source for ua in target.scalars(q)}


def test_base_import(legacy, legacy_engine, target):
    uid = legacy.user(1001, photo_file_id="secret-file", photo_url="https://x/p.jpg")
    for day in range(1, 4):
        legacy.entry(uid, naive(2026, 3, day), note=f"n{day}")

    report = run(legacy_engine, target)

    user = target.scalars(select(AppUser)).one()
    assert (user.telegram_id, user.legacy_id, user.is_member) == (1001, uid, True)
    assert user.photo_url == "https://x/p.jpg"
    rows = entries(target)
    assert len(rows) == 3
    s26 = season_id(target, 2026)
    e = rows[0]
    assert e.season_id == s26
    assert e.occurred_at == dt.datetime(2026, 3, 1, 9, 0, tzinfo=UTC)
    assert (e.consistency, e.size, e.shape, e.location) == ("normale", "media", None, "lavoro")
    assert e.xp_awarded == 50
    assert e.weight_g == load_season_config(2026).size["media"].weight_g
    assert e.note == "n1"
    assert e.deleted_at is None

    stats = target.get(UserSeasonStats, (user.id, s26))
    assert (stats.total, stats.xp, stats.streak_max) == (3, 150, 3)
    assert stats.streak_cur == 0
    assert stats.counts["consistency"] == {"normale": 3}

    season = target.get(Season, s26)
    assert season.config["year"] == 2026
    assert len(season.config["achievements"]) == len(load_season_config(2026).achievements)
    defs = target.scalar(
        select(text("count(*)")).select_from(AchievementDef).where(AchievementDef.season_id == s26)
    )
    assert defs == len(load_season_config(2026).achievements)

    assert report.tables["app_user"].inserted == 1
    assert report.tables["poop_entry"].inserted == 3
    assert report.tables["user_season_stats"].inserted == 1
    got = unlocks(target)
    assert {"first", "streak_3"} <= got.keys()
    assert set(got.values()) == {"engine"}
    assert report.unlocks[2026] == {"legacy": 0, "engine": len(got)}
    assert report.total_changes > 0


def test_second_run_changes_nothing(legacy, legacy_engine, target):
    uid = legacy.user(1001)
    for i in range(6):
        legacy.entry(
            uid, naive(2026, 5, 1 + i), consistency="pellets", location="home", lat=45.0, lng=9.0
        )
    legacy.unlock(uid, "first", naive(2026, 5, 1, 9, 1))
    legacy.unlock(uid, "ghost_badge", naive(2026, 5, 1, 9, 1))

    first = run(legacy_engine, target)
    assert first.total_changes > 0
    second = run(legacy_engine, target)

    assert second.total_changes == 0, second.lines()
    assert second.skipped == first.skipped
    assert second.unlocks == first.unlocks


def test_delta_soft_delete_insert_update_restore(legacy, legacy_engine, target):
    uid = legacy.user(1001)
    ids = [legacy.entry(uid, naive(2026, 6, 1 + i)) for i in range(5)]
    run(legacy_engine, target)
    assert {"first", "five"} <= unlocks(target, "engine").keys()

    legacy.execute("DELETE FROM poopentry WHERE id = :id", id=ids[0])
    legacy.execute("UPDATE poopentry SET size = 'XL', xp_awarded = 99 WHERE id = :id", id=ids[1])
    new_id = legacy.entry(uid, naive(2026, 7, 1))
    legacy.execute("DELETE FROM poopentry WHERE id = :id", id=ids[2])

    report = run(legacy_engine, target)
    pe = report.tables["poop_entry"]
    assert (pe.inserted, pe.updated, pe.deleted, pe.restored) == (1, 1, 2, 0)
    rows = {e.legacy_id: e for e in entries(target)}
    assert rows[ids[0]].deleted_at == NOW
    assert rows[ids[1]].size == "boss" and rows[ids[1]].xp_awarded == 99
    assert rows[ids[1]].weight_g == load_season_config(2026).size["boss"].weight_g
    assert rows[new_id].deleted_at is None
    engine = unlocks(target, "engine")
    assert "first" in engine and "five" not in engine
    assert report.tables["user_achievement"].deleted >= 1
    stats = target.scalars(select(UserSeasonStats)).one()
    assert stats.total == 4

    legacy.execute(
        "INSERT INTO poopentry (id, user_id, consistency, size, location, xp_awarded, created_at)"
        " VALUES (:id, :u, 'normal', 'M', 'work', 50, :at)",
        id=ids[0],
        u=uid,
        at=naive(2026, 6, 1),
    )
    report = run(legacy_engine, target)
    assert report.tables["poop_entry"].restored == 1
    assert rows[ids[0]].deleted_at is None
    assert "five" in unlocks(target, "engine")


def test_new_year_utc_boundary_goes_to_next_season(legacy, legacy_engine, target):
    uid = legacy.user(1001)
    legacy.entry(uid, naive(2026, 12, 31, 22, 59))
    legacy.entry(uid, naive(2026, 12, 31, 23, 30))

    report = run(legacy_engine, target, now=dt.datetime(2027, 1, 2, tzinfo=UTC))

    late, new_year = entries(target)
    assert late.season_id == season_id(target, 2026)
    assert late.local_date == dt.date(2026, 12, 31)
    assert new_year.season_id == season_id(target, 2027)
    assert new_year.local_date == dt.date(2027, 1, 1)
    assert target.get(Season, season_id(target, 2027)).config["year"] == 2027
    assert report.entries == {2026: 1, 2027: 1}
    assert len(target.scalars(select(UserSeasonStats)).all()) == 2


def test_entry_outside_any_season_is_skipped(legacy, legacy_engine, target):
    uid = legacy.user(1001)
    legacy.entry(uid, naive(2025, 12, 31, 22, 0))
    report = run(legacy_engine, target)
    assert entries(target) == []
    assert report.skipped["entry_no_season"] == 1


def test_pellets_become_hard_with_pellet_shape(legacy, legacy_engine, target):
    uid = legacy.user(1001)
    legacy.entry(uid, naive(2026, 2, 1), consistency="pellets", size="S")
    run(legacy_engine, target)
    (e,) = entries(target)
    assert (e.consistency, e.shape, e.size) == ("dura", "palline", "piccola")
    stats = target.scalars(select(UserSeasonStats)).one()
    assert stats.counts["shape"] == {"palline": 1}


def test_home_coordinates_dropped(legacy, legacy_engine, target):
    uid = legacy.user(1001)
    legacy.entry(uid, naive(2026, 2, 1), location="home", lat=45.1, lng=9.1, accuracy=10)
    legacy.entry(uid, naive(2026, 2, 2), location="work", lat=45.2, lng=9.2, accuracy=20)
    report = run(legacy_engine, target)
    home, work = entries(target)
    assert (home.location, home.lat, home.lng, home.accuracy) == ("casa", None, None, None)
    assert (work.lat, work.lng, work.accuracy) == (45.2, 9.2, 20)
    assert report.home_coords_dropped == 1


def test_legacy_achievement_copied_engine_not_duplicated(legacy, legacy_engine, target):
    uid = legacy.user(1001)
    for i in range(5):
        legacy.entry(uid, naive(2026, 4, 1 + i))
    legacy.unlock(uid, "first", naive(2026, 4, 1, 9, 0))

    report = run(legacy_engine, target)
    run(legacy_engine, target)

    rows = target.scalars(select(UserAchievement)).all()
    by_code = {ua.code: ua for ua in rows}
    assert len(rows) == len(by_code)
    assert by_code["first"].source == "legacy"
    assert by_code["first"].unlocked_at == dt.datetime(2026, 4, 1, 9, 0, tzinfo=UTC)
    assert by_code["five"].source == "engine"
    assert by_code["five"].unlocked_at == dt.datetime(2026, 4, 5, 9, 0, tzinfo=UTC)
    assert report.unlocks[2026] == {"legacy": 1, "engine": len(rows) - 1}


def test_legacy_wins_over_existing_engine_unlock(legacy, legacy_engine, target):
    uid = legacy.user(1001)
    legacy.entry(uid, naive(2026, 4, 1))
    run(legacy_engine, target)
    assert unlocks(target) == {"first": "engine"}

    legacy.unlock(uid, "first", naive(2026, 4, 1, 9, 0))
    run(legacy_engine, target)
    assert unlocks(target) == {"first": "legacy"}


def test_unknown_legacy_achievement_counted(legacy, legacy_engine, target):
    uid = legacy.user(1001)
    legacy.unlock(uid, "not_in_config", naive(2026, 4, 1))
    legacy.unlock(uid, "first", naive(2025, 4, 1))
    report = run(legacy_engine, target)
    assert target.scalars(select(UserAchievement)).all() == []
    assert report.skipped["unknown_achievement"] == 1
    assert report.skipped["achievement_no_season"] == 1


def test_telegram_id_above_int32(legacy, legacy_engine, target):
    big = 2**31 + 12345
    uid = legacy.user(big)
    legacy.entry(uid, naive(2026, 1, 10))
    run(legacy_engine, target)
    assert target.scalars(select(AppUser.telegram_id)).one() == big


def test_existing_user_with_same_telegram_id_is_linked(legacy, legacy_engine, target):
    target.add(AppUser(telegram_id=777, first_name="Nuovo"))
    target.flush()
    uid = legacy.user(777)
    report = run(legacy_engine, target)
    user = target.scalars(select(AppUser)).one()
    assert user.legacy_id == uid and user.is_member
    assert report.tables["app_user"].updated == 1


def test_source_transaction_is_read_only(legacy, legacy_engine, target, monkeypatch):
    from app.porting import legacy as mod

    seen: list[str] = []
    original = mod.read_source

    def spy(conn):
        seen.append(conn.execute(text("SHOW transaction_read_only")).scalar_one())
        return original(conn)

    monkeypatch.setattr(mod, "read_source", spy)
    run(legacy_engine, target)
    assert seen == ["on"]


@pytest.mark.parametrize("bad", [{"consistency": "weird"}, {"size": "XXL"}])
def test_unmappable_entry_skipped(legacy, legacy_engine, target, bad):
    uid = legacy.user(1001)
    legacy.entry(uid, naive(2026, 2, 1), **bad)
    report = run(legacy_engine, target)
    assert entries(target) == []
    assert report.skipped["entry_unmappable"] == 1
