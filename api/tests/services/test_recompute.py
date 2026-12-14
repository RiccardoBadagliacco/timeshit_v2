import datetime as dt

from sqlalchemy import Engine, select, text

from app.db_locks import WRITE_LOCK_KEY
from app.gamification import compute_xp, load_season_config
from app.models import AppUser, PoopEntry, Season, UserAchievement, UserSeasonStats
from app.services.recompute import (
    USER_LOCK_NAMESPACE,
    lock_user_for_write,
    recompute_user_season,
)
from app.services.season_catalog import ensure_season_catalog

UTC = dt.UTC
CFG = load_season_config(2027)
XP = compute_xp(CFG, "normale", "media", "lavoro")


def make_user(session, telegram_id: int = 7001) -> AppUser:
    user = AppUser(telegram_id=telegram_id, is_member=True)
    session.add(user)
    session.flush()
    return user


def season_2027(session) -> Season:
    season = session.scalars(select(Season).where(Season.year == 2027)).one()
    ensure_season_catalog(session, season)
    return season


def add_entry(session, user, season, at: dt.datetime, **kw) -> PoopEntry:
    values = {
        "consistency": "normale",
        "size": "media",
        "location": "lavoro",
        "xp_awarded": XP,
        "weight_g": CFG.size["media"].weight_g,
    } | kw
    entry = PoopEntry(user_id=user.id, season_id=season.id, occurred_at=at, **values)
    session.add(entry)
    session.flush()
    return entry


def engine_unlocks(session, user, season) -> set[str]:
    rows = session.scalars(
        select(UserAchievement).where(
            UserAchievement.user_id == user.id,
            UserAchievement.season_id == season.id,
            UserAchievement.source == "engine",
        )
    )
    return {ua.code for ua in rows}


NOW = dt.datetime(2027, 3, 10, 12, 0, tzinfo=UTC)


def test_recompute_writes_stats_and_unlocks(svc_session):
    user, season = make_user(svc_session), season_2027(svc_session)
    add_entry(svc_session, user, season, NOW)

    result = recompute_user_season(svc_session, user.id, season, NOW)

    assert "first" in result.new_unlocks
    assert result.removed_unlocks == ()
    assert result.stats_inserted
    assert (result.stats.total, result.stats.xp) == (1, XP)
    stats = svc_session.get(UserSeasonStats, (user.id, season.id))
    assert (stats.total, stats.xp, stats.streak_cur) == (1, XP, 1)
    assert "first" in engine_unlocks(svc_session, user, season)


def test_recompute_is_idempotent(svc_session):
    user, season = make_user(svc_session), season_2027(svc_session)
    add_entry(svc_session, user, season, NOW)
    recompute_user_season(svc_session, user.id, season, NOW)

    again = recompute_user_season(svc_session, user.id, season, NOW)

    assert (again.new_unlocks, again.removed_unlocks) == ((), ())
    assert not again.stats_inserted
    assert not again.stats_updated


def test_removed_entries_revoke_engine_unlocks_but_never_legacy(svc_session):
    user, season = make_user(svc_session), season_2027(svc_session)
    svc_session.add(
        UserAchievement(user_id=user.id, season_id=season.id, code="five", source="legacy")
    )
    entry = add_entry(svc_session, user, season, NOW)
    recompute_user_season(svc_session, user.id, season, NOW)
    assert "first" in engine_unlocks(svc_session, user, season)

    entry.deleted_at, entry.deleted_by = NOW, "user"
    svc_session.flush()
    result = recompute_user_season(svc_session, user.id, season, NOW)

    assert "first" in result.removed_unlocks
    assert engine_unlocks(svc_session, user, season) == set()
    legacy = svc_session.scalars(
        select(UserAchievement.code).where(UserAchievement.source == "legacy")
    ).all()
    assert legacy == ["five"]
    stats = svc_session.get(UserSeasonStats, (user.id, season.id))
    assert (stats.total, stats.xp, stats.streak_cur) == (0, 0, 0)


def test_no_entries_creates_no_stats_row(svc_session):
    user, season = make_user(svc_session), season_2027(svc_session)
    result = recompute_user_season(svc_session, user.id, season, NOW)
    assert not result.stats_inserted
    assert svc_session.get(UserSeasonStats, (user.id, season.id)) is None


def test_recompute_only_looks_at_the_given_user_and_season(svc_session):
    user, other = make_user(svc_session), make_user(svc_session, 7002)
    season = season_2027(svc_session)
    add_entry(svc_session, user, season, NOW)
    add_entry(svc_session, other, season, NOW)
    add_entry(svc_session, other, season, NOW + dt.timedelta(hours=1))

    result = recompute_user_season(svc_session, user.id, season, NOW)

    assert result.stats.total == 1
    assert svc_session.get(UserSeasonStats, (other.id, season.id)) is None


def test_user_lock_lives_apart_from_the_shared_write_lock(engine: Engine, svc_engine, svc_session):
    user = make_user(svc_session)
    lock_user_for_write(svc_session, user.id)

    def try_lock(sql: str, **params) -> bool:
        with svc_engine.connect() as other:
            return other.execute(text(sql), params).scalar_one()

    same = "SELECT pg_try_advisory_xact_lock(CAST(:ns AS integer), CAST(:uid AS integer))"
    assert try_lock(same, ns=USER_LOCK_NAMESPACE, uid=user.id) is False
    assert try_lock(same, ns=USER_LOCK_NAMESPACE, uid=user.id + 1) is True
    assert (
        try_lock("SELECT pg_try_advisory_xact_lock(CAST(:k AS bigint))", k=WRITE_LOCK_KEY) is True
    )
    assert try_lock("SELECT pg_try_advisory_xact_lock_shared(CAST(:k AS bigint))", k=WRITE_LOCK_KEY)
