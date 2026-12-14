from datetime import UTC, datetime

import pytest

from app.services.seasons import (
    SeasonNotFound,
    current_season,
    is_writable,
    list_seasons,
    resolve_season,
    season_by_year,
)


def test_current_season_is_chosen_by_date_not_status(migrated_session):
    assert current_season(migrated_session, datetime(2026, 12, 14, 12, tzinfo=UTC)).year == 2026
    assert current_season(migrated_session, datetime(2027, 3, 1, tzinfo=UTC)).year == 2027


def test_new_year_boundary_follows_rome(migrated_session):
    assert current_season(migrated_session, datetime(2026, 12, 31, 22, 59, tzinfo=UTC)).year == 2026
    assert current_season(migrated_session, datetime(2026, 12, 31, 23, 0, tzinfo=UTC)).year == 2027


def test_no_season_covers_date(migrated_session):
    with pytest.raises(SeasonNotFound):
        current_season(migrated_session, datetime(2030, 6, 1, tzinfo=UTC))


def test_resolve_and_writable(migrated_session):
    now = datetime(2027, 2, 1, tzinfo=UTC)
    assert resolve_season(migrated_session, None, now).year == 2027
    past = resolve_season(migrated_session, 2026, now)
    assert past.year == 2026
    assert not is_writable(past, now)
    assert is_writable(season_by_year(migrated_session, 2027), now)
    with pytest.raises(SeasonNotFound):
        season_by_year(migrated_session, 1999)


def test_list_seasons_newest_first(migrated_session):
    assert [s.year for s in list_seasons(migrated_session)][:2] == [2027, 2026]
