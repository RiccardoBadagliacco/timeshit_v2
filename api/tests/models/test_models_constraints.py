from datetime import UTC, date, datetime

import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.models import (
    AchievementDef,
    AppUser,
    Outbox,
    PoopEntry,
    Season,
    UserAchievement,
    UserSeasonStats,
)

NOW = datetime(2027, 3, 1, 8, 30, tzinfo=UTC)


def _season(session, year=2027) -> Season:
    return session.scalars(select(Season).where(Season.year == year)).one()


def _user(session, telegram_id=123, **kw) -> AppUser:
    user = AppUser(telegram_id=telegram_id, **kw)
    session.add(user)
    session.flush()
    return user


def _entry(user, season, **kw) -> PoopEntry:
    data = dict(
        user_id=user.id,
        season_id=season.id,
        occurred_at=NOW,
        consistency="normale",
        size="media",
        location="casa",
        xp_awarded=10,
        weight_g=200,
    )
    data.update(kw)
    return PoopEntry(**data)


def _assert_integrity_error(session, obj):
    session.add(obj)
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


def test_second_active_season_rejected(migrated_session):
    _assert_integrity_error(
        migrated_session,
        Season(
            year=2028,
            starts_at=datetime(2027, 12, 31, 23, tzinfo=UTC),
            ends_at=datetime(2028, 12, 31, 23, tzinfo=UTC),
            status="active",
        ),
    )


def test_additional_archived_season_allowed(migrated_session):
    migrated_session.add(
        Season(
            year=2025,
            starts_at=datetime(2024, 12, 31, 23, tzinfo=UTC),
            ends_at=datetime(2025, 12, 31, 23, tzinfo=UTC),
            status="archived",
        )
    )
    migrated_session.flush()


@pytest.mark.parametrize(
    "kw",
    [
        {"status": "paused"},
        {"ends_at": datetime(2028, 12, 31, 23, tzinfo=UTC)},
    ],
)
def test_season_checks(migrated_session, kw):
    data = dict(
        year=2029,
        starts_at=datetime(2028, 12, 31, 23, tzinfo=UTC),
        ends_at=datetime(2029, 12, 31, 23, tzinfo=UTC),
        status="archived",
    )
    data.update(kw)
    _assert_integrity_error(migrated_session, Season(**data))


def test_season_year_unique(migrated_session):
    _assert_integrity_error(
        migrated_session,
        Season(
            year=2026,
            starts_at=datetime(2025, 12, 31, 23, tzinfo=UTC),
            ends_at=datetime(2026, 12, 31, 23, tzinfo=UTC),
            status="archived",
        ),
    )


def test_telegram_id_bigint(migrated_session):
    big = 2**31 + 12345
    user = _user(migrated_session, telegram_id=big)
    migrated_session.expire_all()
    assert migrated_session.get(AppUser, user.id).telegram_id == big
    assert user.is_member is False


def test_telegram_id_unique(migrated_session):
    _user(migrated_session, telegram_id=42)
    _assert_integrity_error(migrated_session, AppUser(telegram_id=42))


def test_user_legacy_id_unique(migrated_session):
    _user(migrated_session, telegram_id=1, legacy_id=7)
    _assert_integrity_error(migrated_session, AppUser(telegram_id=2, legacy_id=7))


def test_entry_defaults_and_valid_coords(migrated_session):
    season = _season(migrated_session)
    user = _user(migrated_session)
    entry = _entry(user, season, lat=45.46, lng=9.19, duration_s=0)
    migrated_session.add(entry)
    migrated_session.flush()
    migrated_session.refresh(entry)
    assert entry.tags == []
    assert entry.note_private is False
    assert entry.deleted_at is None and entry.deleted_by is None


@pytest.mark.parametrize("by", ["porting", "user"])
def test_entry_soft_delete_pair_accepted(migrated_session, by):
    season = _season(migrated_session)
    user = _user(migrated_session)
    migrated_session.add(_entry(user, season, deleted_at=NOW, deleted_by=by))
    migrated_session.flush()


@pytest.mark.parametrize(
    "kw",
    [
        {"deleted_at": NOW},
        {"deleted_by": "user"},
        {"deleted_at": NOW, "deleted_by": "admin"},
        {"deleted_at": NOW, "deleted_by": ""},
    ],
)
def test_entry_soft_delete_marker_checks(migrated_session, kw):
    season = _season(migrated_session)
    user = _user(migrated_session)
    _assert_integrity_error(migrated_session, _entry(user, season, **kw))


@pytest.mark.parametrize(
    "kw",
    [
        {"lat": 45.0},
        {"lng": 9.0},
        {"lat": 91.0, "lng": 9.0},
        {"lat": 45.0, "lng": -181.0},
        {"duration_s": -1},
        {"xp_awarded": -1},
        {"weight_g": -1},
    ],
)
def test_entry_checks(migrated_session, kw):
    season = _season(migrated_session)
    user = _user(migrated_session)
    _assert_integrity_error(migrated_session, _entry(user, season, **kw))


def test_entry_legacy_id_unique(migrated_session):
    season = _season(migrated_session)
    user = _user(migrated_session)
    migrated_session.add(_entry(user, season, legacy_id=99))
    migrated_session.flush()
    _assert_integrity_error(migrated_session, _entry(user, season, legacy_id=99))


def test_entry_accepts_free_text_codes(migrated_session):
    season = _season(migrated_session)
    user = _user(migrated_session)
    migrated_session.add(
        _entry(user, season, consistency="boh", size="enorme", shape="cubo", location="luna")
    )
    migrated_session.flush()


def _achievement(session, season, code="first"):
    session.add(
        AchievementDef(season_id=season.id, code=code, title="Primo", condition={"total": 1})
    )
    session.flush()


def test_user_achievement_unique(migrated_session):
    season = _season(migrated_session)
    user = _user(migrated_session)
    _achievement(migrated_session, season)
    migrated_session.add(
        UserAchievement(user_id=user.id, season_id=season.id, code="first", source="engine")
    )
    migrated_session.flush()
    _assert_integrity_error(
        migrated_session,
        UserAchievement(user_id=user.id, season_id=season.id, code="first", source="legacy"),
    )


def test_user_achievement_source_check(migrated_session):
    season = _season(migrated_session)
    user = _user(migrated_session)
    _achievement(migrated_session, season)
    _assert_integrity_error(
        migrated_session,
        UserAchievement(user_id=user.id, season_id=season.id, code="first", source="manual"),
    )


def test_user_achievement_requires_definition_in_season(migrated_session):
    archived = _season(migrated_session, 2026)
    active = _season(migrated_session, 2027)
    user = _user(migrated_session)
    _achievement(migrated_session, archived)
    _assert_integrity_error(
        migrated_session,
        UserAchievement(user_id=user.id, season_id=active.id, code="first", source="engine"),
    )


def test_user_delete_restricted(migrated_session):
    season = _season(migrated_session)
    user = _user(migrated_session)
    migrated_session.add(UserSeasonStats(user_id=user.id, season_id=season.id))
    migrated_session.flush()
    migrated_session.delete(user)
    with pytest.raises(IntegrityError):
        migrated_session.flush()
    migrated_session.rollback()


def test_stats_and_outbox_defaults(migrated_session):
    season = _season(migrated_session)
    user = _user(migrated_session)
    stats = UserSeasonStats(user_id=user.id, season_id=season.id)
    msg = Outbox(kind="notify", payload={"x": 1})
    migrated_session.add_all([stats, msg])
    migrated_session.flush()
    migrated_session.refresh(stats)
    migrated_session.refresh(msg)
    assert (stats.total, stats.xp, stats.streak_max, stats.counts) == (0, 0, 0, {})
    assert msg.attempts == 0 and msg.sent_at is None


def test_local_date_generated_in_rome_tz(migrated_session):
    season = _season(migrated_session, 2026)
    user = _user(migrated_session)
    new_year = _entry(user, season, occurred_at=datetime(2026, 12, 31, 23, 30, tzinfo=UTC))
    summer = _entry(user, season, occurred_at=datetime(2026, 6, 30, 22, 30, tzinfo=UTC))
    winter = _entry(user, season, occurred_at=datetime(2026, 1, 15, 22, 59, tzinfo=UTC))
    migrated_session.add_all([new_year, summer, winter])
    migrated_session.flush()
    migrated_session.refresh(new_year)
    assert new_year.local_date == date(2027, 1, 1)
    assert summer.local_date == date(2026, 7, 1)
    assert winter.local_date == date(2026, 1, 15)


def test_local_date_not_writable(migrated_session):
    season = _season(migrated_session)
    user = _user(migrated_session)
    migrated_session.add(_entry(user, season, local_date=date(2000, 1, 1)))
    with pytest.raises(DBAPIError):
        migrated_session.flush()
    migrated_session.rollback()


@pytest.mark.parametrize(
    "kw",
    [
        {"total": -1},
        {"xp": -1},
        {"weight_g": -1},
        {"streak_cur": -1},
        {"streak_max": -1},
    ],
)
def test_stats_checks(migrated_session, kw):
    season = _season(migrated_session)
    user = _user(migrated_session)
    _assert_integrity_error(
        migrated_session, UserSeasonStats(user_id=user.id, season_id=season.id, **kw)
    )


def test_poop_entry_indexes_are_partial(migrated_session):
    rows = migrated_session.execute(
        text(
            "SELECT indexname, indexdef FROM pg_indexes "
            "WHERE tablename = 'poop_entry' AND indexname LIKE 'ix_poop_entry_%'"
        )
    ).all()
    defs = {r.indexname: r.indexdef for r in rows}
    assert set(defs) == {
        "ix_poop_entry_season_user_occurred",
        "ix_poop_entry_season_local_date",
        "ix_poop_entry_season_occurred",
        "ix_poop_entry_user",
        "ix_poop_entry_city_id",
    }
    place = defs.pop("ix_poop_entry_city_id")
    assert "(city_id)" in place and "WHERE (city_id IS NOT NULL)" in place
    assert all("WHERE (deleted_at IS NULL)" in d for d in defs.values())
    legacy = migrated_session.execute(
        text("SELECT indexdef FROM pg_indexes WHERE indexname = 'uq_poop_entry_legacy_id'")
    ).scalar_one()
    assert "WHERE" not in legacy


def test_user_achievement_has_no_direct_season_fk(migrated_session):
    fks = inspect(migrated_session.connection()).get_foreign_keys("user_achievement")
    targets = {(fk["referred_table"], tuple(fk["constrained_columns"])) for fk in fks}
    assert targets == {
        ("app_user", ("user_id",)),
        ("achievement_def", ("season_id", "code")),
    }
