import datetime as dt

import pytest
from psycopg.errors import LockNotAvailable
from sqlalchemy import Engine, func, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db_locks import WRITE_LOCK_KEY, lock_shared_for_app_write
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


def test_resolved_place_survives_a_delta_and_resets_when_the_position_moves(
    legacy, legacy_engine, target
):
    uid = legacy.user(1001)
    kept = legacy.entry(uid, naive(2026, 2, 1), location="work", lat=45.2, lng=9.2)
    moved = legacy.entry(uid, naive(2026, 2, 2), location="work", lat=45.3, lng=9.3)
    run(legacy_engine, target)
    target.execute(
        text(
            "INSERT INTO geo_city (geoname_id, name, country_code, lat, lng, population) "
            "VALUES (1, 'Somewhere', 'IT', 45.2, 9.2, 1000)"
        )
    )
    target.execute(
        text(
            "UPDATE poop_entry SET city_id = 1, country_code = 'IT', geo_resolved_at = :t"
        ),
        {"t": NOW},
    )
    target.expire_all()
    legacy.execute("UPDATE poopentry SET lat = 46.0, lng = 10.0 WHERE id = :id", id=moved)

    report = run(legacy_engine, target)

    by_legacy = {e.legacy_id: e for e in entries(target)}
    assert by_legacy[kept].city_id == 1 and by_legacy[kept].geo_resolved_at == NOW
    assert (by_legacy[moved].lat, by_legacy[moved].lng) == (46.0, 10.0)
    assert (
        by_legacy[moved].city_id,
        by_legacy[moved].country_code,
        by_legacy[moved].geo_resolved_at,
    ) == (None, None, None)
    assert report.tables["poop_entry"].updated == 1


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
    assert user.legacy_id == uid
    assert not user.is_member
    assert user.first_name == "Nuovo"
    assert report.tables["app_user"].updated == 1


def test_new_user_is_member_and_later_edits_survive(legacy, legacy_engine, target):
    uid = legacy.user(1001, username="from_legacy", first_name="Tizio", photo_url=None)
    run(legacy_engine, target)
    user = target.scalars(select(AppUser)).one()
    assert user.is_member and user.username == "from_legacy"

    user.is_member = False
    user.username = "edited_in_v3"
    user.first_name = None
    target.flush()
    legacy.execute(
        "UPDATE \"user\" SET username = 'renamed', first_name = 'Caio',"
        " photo_url = 'https://x/p.jpg' WHERE id = :id",
        id=uid,
    )
    report = run(legacy_engine, target)

    user = target.scalars(select(AppUser)).one()
    assert not user.is_member
    assert user.username == "edited_in_v3"
    assert (user.first_name, user.photo_url) == ("Caio", "https://x/p.jpg")
    assert report.tables["app_user"].updated == 1
    assert run(legacy_engine, target).total_changes == 0


def test_source_transaction_is_read_only(legacy, legacy_engine, target, monkeypatch):
    from app.porting import legacy as mod

    seen: list[tuple[str, str]] = []
    original = mod.read_source

    def spy(conn):
        seen.append(
            (
                conn.execute(text("SHOW transaction_read_only")).scalar_one(),
                conn.execute(text("SHOW transaction_isolation")).scalar_one(),
            )
        )
        return original(conn)

    monkeypatch.setattr(mod, "read_source", spy)
    run(legacy_engine, target)
    assert seen == [("on", "repeatable read")]


def test_source_is_read_from_one_snapshot(legacy, legacy_engine, target, monkeypatch):
    from app.porting import legacy as mod

    first = legacy.user(1001)
    legacy.entry(first, naive(2026, 3, 1))
    original = mod.read_source

    def read_while_bot_writes(conn):
        before = conn.execute(text("SELECT count(*) FROM poopentry")).scalar_one()
        late = legacy.user(1002)
        legacy.entry(late, naive(2026, 3, 2))
        data = original(conn)
        assert before == len(data.entries) == 1 and len(data.users) == 1
        return data

    monkeypatch.setattr(mod, "read_source", read_while_bot_writes)
    run(legacy_engine, target)
    assert len(entries(target)) == 1
    assert len(target.scalars(select(AppUser)).all()) == 1


@pytest.mark.parametrize("bad", [{"consistency": "weird"}, {"size": "XXL"}])
def test_unmappable_entry_skipped(legacy, legacy_engine, target, bad):
    uid = legacy.user(1001)
    legacy.entry(uid, naive(2026, 2, 1), **bad)
    report = run(legacy_engine, target)
    assert entries(target) == []
    assert report.skipped["entry_unmappable"] == 1


def _delete_in_v3(target: Session, legacy_id: int, by: str) -> PoopEntry:
    entry = target.scalars(select(PoopEntry).where(PoopEntry.legacy_id == legacy_id)).one()
    entry.deleted_at, entry.deleted_by = NOW, by
    target.flush()
    return entry


def test_soft_delete_marks_porting_and_restore_clears_it(legacy, legacy_engine, target):
    uid = legacy.user(1001)
    gone = legacy.entry(uid, naive(2026, 6, 1))
    legacy.entry(uid, naive(2026, 6, 2))
    run(legacy_engine, target)
    legacy.execute("DELETE FROM poopentry WHERE id = :id", id=gone)

    run(legacy_engine, target)
    row = target.scalars(select(PoopEntry).where(PoopEntry.legacy_id == gone)).one()
    assert (row.deleted_at, row.deleted_by) == (NOW, "porting")

    legacy.execute(
        "INSERT INTO poopentry (id, user_id, consistency, size, location, xp_awarded, created_at)"
        " VALUES (:id, :u, 'normal', 'M', 'work', 50, :at)",
        id=gone,
        u=uid,
        at=naive(2026, 6, 1),
    )
    report = run(legacy_engine, target)
    assert report.tables["poop_entry"].restored == 1
    assert (row.deleted_at, row.deleted_by) == (None, None)


def test_entry_deleted_by_user_is_neither_restored_nor_updated(legacy, legacy_engine, target):
    uid = legacy.user(1001)
    mine = legacy.entry(uid, naive(2026, 6, 1), note="legacy text")
    other = legacy.entry(uid, naive(2026, 6, 2))
    run(legacy_engine, target)
    removed = _delete_in_v3(target, mine, "user")
    run(legacy_engine, target)
    assert removed.deleted_by == "user"

    legacy.execute("UPDATE poopentry SET size = 'XL', xp_awarded = 99 WHERE id = :id", id=mine)
    legacy.execute("UPDATE poopentry SET note = 'changed' WHERE id = :id", id=other)
    report = run(legacy_engine, target)

    assert (removed.deleted_at, removed.deleted_by) == (NOW, "user")
    assert (removed.size, removed.xp_awarded, removed.note) == ("media", 50, "legacy text")
    pe = report.tables["poop_entry"]
    assert (pe.updated, pe.restored, pe.deleted) == (1, 0, 0)
    assert report.skipped["entry_deleted_by_user"] == 1
    stats = target.scalars(select(UserSeasonStats)).one()
    assert (stats.total, stats.xp) == (1, 50)
    assert run(legacy_engine, target).total_changes == 0


def test_entry_deleted_by_user_stays_when_legacy_deletes_it_too(legacy, legacy_engine, target):
    uid = legacy.user(1001)
    mine = legacy.entry(uid, naive(2026, 6, 1))
    legacy.entry(uid, naive(2026, 6, 2))
    run(legacy_engine, target)
    removed = _delete_in_v3(target, mine, "user")
    legacy.execute("DELETE FROM poopentry WHERE id = :id", id=mine)

    report = run(legacy_engine, target)

    assert (removed.deleted_at, removed.deleted_by) == (NOW, "user")
    assert report.tables["poop_entry"].deleted == 0


def _try_lock(session: Session, *, shared: bool) -> bool:
    fn = "pg_try_advisory_xact_lock_shared" if shared else "pg_try_advisory_xact_lock"
    return session.scalar(text(f"SELECT {fn}(CAST(:key AS bigint))"), {"key": WRITE_LOCK_KEY})


def test_porting_waits_for_in_flight_app_write(legacy, legacy_engine, target, v3_engine):
    legacy.user(1001)
    with Session(v3_engine) as app:
        lock_shared_for_app_write(app)
        target.execute(text("SET LOCAL lock_timeout = '200ms'"))
        with pytest.raises(OperationalError) as exc:
            port_legacy(legacy_engine, target, now=NOW)
        assert isinstance(exc.value.orig, LockNotAvailable)
        target.rollback()

        app.rollback()
        run(legacy_engine, target)
    assert len(target.scalars(select(AppUser)).all()) == 1


def test_porting_lock_is_held_until_its_transaction_ends(legacy, legacy_engine, v3_engine):
    legacy.user(1001)
    with Session(v3_engine) as porting, Session(v3_engine) as app:
        port_legacy(legacy_engine, porting, now=NOW)
        assert not _try_lock(app, shared=True)
        app.rollback()
        porting.rollback()
        assert _try_lock(app, shared=True)


def test_app_writers_share_the_lock_but_exclude_porting(v3_engine):
    with Session(v3_engine) as one, Session(v3_engine) as two, Session(v3_engine) as porting:
        lock_shared_for_app_write(one)
        assert _try_lock(two, shared=True)
        assert not _try_lock(porting, shared=False)


def test_entry_moved_across_seasons_recomputes_old_and_new(legacy, legacy_engine, target):
    uid = legacy.user(1001)
    moving = legacy.entry(uid, naive(2026, 12, 30), xp_awarded=40)
    legacy.entry(uid, naive(2026, 12, 29), xp_awarded=50)
    after_new_year = dt.datetime(2027, 1, 10, tzinfo=UTC)
    run(legacy_engine, target, now=after_new_year)
    user = target.scalars(select(AppUser)).one()
    s26, s27 = season_id(target, 2026), season_id(target, 2027)
    assert target.get(UserSeasonStats, (user.id, s26)).total == 2
    assert target.get(UserSeasonStats, (user.id, s27)) is None

    legacy.execute(
        "UPDATE poopentry SET created_at = :at WHERE id = :id", id=moving, at=naive(2027, 1, 5)
    )
    run(legacy_engine, target, now=after_new_year)

    old = target.get(UserSeasonStats, (user.id, s26))
    new = target.get(UserSeasonStats, (user.id, s27))
    assert (old.total, old.xp, old.streak_max) == (1, 50, 1)
    assert (new.total, new.xp, new.streak_max) == (1, 40, 1)
    assert new.last_at == dt.datetime(2027, 1, 5, 9, 0, tzinfo=UTC)
    moved = target.scalars(select(PoopEntry).where(PoopEntry.legacy_id == moving)).one()
    assert moved.season_id == s27
    assert run(legacy_engine, target, now=after_new_year).total_changes == 0


def test_only_entry_leaving_a_season_zeroes_its_stats_and_engine_unlocks(
    legacy, legacy_engine, target
):
    uid = legacy.user(1001)
    only = legacy.entry(uid, naive(2026, 12, 30))
    after_new_year = dt.datetime(2027, 1, 10, tzinfo=UTC)
    run(legacy_engine, target, now=after_new_year)
    user = target.scalars(select(AppUser)).one()
    s26, s27 = season_id(target, 2026), season_id(target, 2027)
    assert "first" in unlocks(target)

    legacy.execute(
        "UPDATE poopentry SET created_at = :at WHERE id = :id", id=only, at=naive(2027, 1, 5)
    )
    run(legacy_engine, target, now=after_new_year)

    old = target.get(UserSeasonStats, (user.id, s26))
    assert (old.total, old.xp, old.weight_g, old.streak_max, old.last_at) == (0, 0, 0, 0, None)
    assert all(not v for v in old.counts.values())
    assert target.get(UserSeasonStats, (user.id, s27)).total == 1
    owned = {
        (ua.season_id, ua.code)
        for ua in target.scalars(select(UserAchievement).where(UserAchievement.user_id == user.id))
    }
    assert (s26, "first") not in owned and (s27, "first") in owned
    assert run(legacy_engine, target, now=after_new_year).total_changes == 0


def test_entry_reassigned_to_another_user_recomputes_both(legacy, legacy_engine, target):
    a, b = legacy.user(1001), legacy.user(1002)
    moving = legacy.entry(a, naive(2026, 3, 1), xp_awarded=40)
    legacy.entry(a, naive(2026, 3, 2), xp_awarded=50)
    legacy.entry(b, naive(2026, 3, 3), xp_awarded=60)
    run(legacy_engine, target)
    app_a = target.scalars(select(AppUser).where(AppUser.legacy_id == a)).one()
    app_b = target.scalars(select(AppUser).where(AppUser.legacy_id == b)).one()
    s26 = season_id(target, 2026)

    legacy.execute("UPDATE poopentry SET user_id = :b WHERE id = :id", id=moving, b=b)
    run(legacy_engine, target)

    sa, sb = (target.get(UserSeasonStats, (u.id, s26)) for u in (app_a, app_b))
    assert (sa.total, sa.xp) == (1, 50)
    assert (sb.total, sb.xp) == (2, 100)
    assert target.scalars(select(PoopEntry.user_id).where(PoopEntry.legacy_id == moving)).one() == (
        app_b.id
    )
    assert run(legacy_engine, target).total_changes == 0


def test_only_entry_reassigned_zeroes_previous_owner(legacy, legacy_engine, target):
    a, b = legacy.user(1001), legacy.user(1002)
    moving = legacy.entry(a, naive(2026, 3, 1), xp_awarded=40)
    legacy.entry(b, naive(2026, 3, 3), xp_awarded=60)
    run(legacy_engine, target)
    app_a = target.scalars(select(AppUser).where(AppUser.legacy_id == a)).one()
    s26 = season_id(target, 2026)

    legacy.execute("UPDATE poopentry SET user_id = :b WHERE id = :id", id=moving, b=b)
    run(legacy_engine, target)

    sa = target.get(UserSeasonStats, (app_a.id, s26))
    assert (sa.total, sa.xp, sa.streak_max, sa.last_at) == (0, 0, 0, None)
    assert not target.scalar(
        select(func.count()).select_from(UserAchievement).where(UserAchievement.user_id == app_a.id)
    )
    assert run(legacy_engine, target).total_changes == 0
