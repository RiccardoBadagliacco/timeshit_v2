from sqlalchemy import func, select

from app.gamification import load_season_config
from app.models import AchievementDef, Season
from app.services.season_catalog import ensure_season_catalog, sync_season_catalog

CFG = load_season_config(2027)


def season_2027(session) -> Season:
    return session.scalars(select(Season).where(Season.year == 2027)).one()


def count_defs(session, season) -> int:
    return session.scalar(
        select(func.count())
        .select_from(AchievementDef)
        .where(AchievementDef.season_id == season.id)
    )


def test_ensure_populates_snapshot_and_definitions(svc_session):
    season = season_2027(svc_session)
    assert season.config == {} and count_defs(svc_session, season) == 0

    changes = ensure_season_catalog(svc_session, season)

    assert changes.season_updated
    assert changes.defs_inserted == len(CFG.achievements)
    assert season.config["year"] == 2027
    assert count_defs(svc_session, season) == len(CFG.achievements)
    first = svc_session.get(AchievementDef, (season.id, "first"))
    assert first.condition == {"type": "total_poops", "count": 1}
    assert first.title == CFG.achievement("first").title


def test_ensure_is_idempotent(svc_session):
    season = season_2027(svc_session)
    ensure_season_catalog(svc_session, season)

    again = ensure_season_catalog(svc_session, season)

    assert (again.season_updated, again.defs_inserted, again.defs_updated) == (False, 0, 0)
    assert count_defs(svc_session, season) == len(CFG.achievements)


def test_ensure_fills_missing_definitions_without_touching_existing_ones(svc_session):
    season = season_2027(svc_session)
    ensure_season_catalog(svc_session, season)
    svc_session.get(AchievementDef, (season.id, "first")).title = "custom"
    svc_session.delete(svc_session.get(AchievementDef, (season.id, "five")))
    season.config = {**season.config, "base_xp": 999}
    svc_session.flush()

    changes = ensure_season_catalog(svc_session, season)

    assert (changes.season_updated, changes.defs_inserted) == (False, 1)
    assert svc_session.get(AchievementDef, (season.id, "first")).title == "custom"
    assert svc_session.get(AchievementDef, (season.id, "five")) is not None
    assert season.config["base_xp"] == 999


def test_overwrite_realigns_snapshot_and_definitions(svc_session):
    season = season_2027(svc_session)
    ensure_season_catalog(svc_session, season)
    svc_session.get(AchievementDef, (season.id, "first")).title = "custom"
    season.config = {**season.config, "base_xp": 999}
    svc_session.flush()

    changes = sync_season_catalog(svc_session, season, CFG, overwrite=True)

    assert changes.season_updated
    assert changes.defs_updated == 1
    assert (
        svc_session.get(AchievementDef, (season.id, "first")).title
        == CFG.achievement("first").title
    )
    assert season.config["base_xp"] == CFG.base_xp

    again = sync_season_catalog(svc_session, season, CFG, overwrite=True)
    assert (again.season_updated, again.defs_inserted, again.defs_updated) == (False, 0, 0)
