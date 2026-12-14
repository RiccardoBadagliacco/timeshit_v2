from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import AppUser, Season, WaterLog
from app.models.water import MAX_WATER_LOG_ML

NOW = datetime(2027, 3, 1, 8, 30, tzinfo=UTC)


def _fixtures(session):
    user = AppUser(telegram_id=555)
    session.add(user)
    session.flush()
    season = session.scalars(select(Season).where(Season.year == 2027)).one()
    return user, season


def _log(user, season, **kw) -> WaterLog:
    data = {"user_id": user.id, "season_id": season.id, "occurred_at": NOW, "amount_ml": 250}
    data.update(kw)
    return WaterLog(**data)


@pytest.mark.parametrize("amount", [0, -1, MAX_WATER_LOG_ML + 1, 100_000])
def test_amount_out_of_range_is_rejected(migrated_session, amount):
    user, season = _fixtures(migrated_session)
    migrated_session.add(_log(user, season, amount_ml=amount))
    with pytest.raises(IntegrityError):
        migrated_session.flush()
    migrated_session.rollback()


@pytest.mark.parametrize("amount", [1, 250, MAX_WATER_LOG_ML])
def test_amount_bounds_are_accepted(migrated_session, amount):
    user, season = _fixtures(migrated_session)
    migrated_session.add(_log(user, season, amount_ml=amount))
    migrated_session.flush()


@pytest.mark.parametrize(
    ("moment", "day"),
    [
        (datetime(2027, 3, 1, 22, 59, tzinfo=UTC), date(2027, 3, 1)),
        (datetime(2027, 3, 1, 23, 0, tzinfo=UTC), date(2027, 3, 2)),
        (datetime(2027, 7, 1, 21, 59, tzinfo=UTC), date(2027, 7, 1)),
        (datetime(2027, 7, 1, 22, 0, tzinfo=UTC), date(2027, 7, 2)),
    ],
)
def test_local_date_is_generated_in_rome_time(migrated_session, moment, day):
    user, season = _fixtures(migrated_session)
    row = _log(user, season, occurred_at=moment)
    migrated_session.add(row)
    migrated_session.flush()
    migrated_session.refresh(row)
    assert row.local_date == day


def test_user_and_season_must_exist(migrated_session):
    user, season = _fixtures(migrated_session)
    for bad in ({"user_id": user.id + 999}, {"season_id": season.id + 999}):
        migrated_session.add(_log(user, season, **bad))
        with pytest.raises(IntegrityError):
            migrated_session.flush()
        migrated_session.rollback()
        user, season = _fixtures(migrated_session)


def test_user_with_water_cannot_be_deleted(migrated_session):
    user, season = _fixtures(migrated_session)
    migrated_session.add(_log(user, season))
    migrated_session.flush()
    migrated_session.delete(user)
    with pytest.raises(IntegrityError):
        migrated_session.flush()
    migrated_session.rollback()
