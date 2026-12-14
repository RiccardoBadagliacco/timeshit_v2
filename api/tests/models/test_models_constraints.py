from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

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
        local_date=date(2027, 3, 1),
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
    assert entry.deleted_at is None


@pytest.mark.parametrize(
    "kw",
    [
        {"lat": 45.0},
        {"lng": 9.0},
        {"lat": 91.0, "lng": 9.0},
        {"lat": 45.0, "lng": -181.0},
        {"duration_s": -1},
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
