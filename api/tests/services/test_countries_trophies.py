import datetime as dt

from sqlalchemy import select

from app.models import PoopEntry, UserAchievement
from app.schemas.entries import EntryCreate
from app.services import entries as svc
from app.services.recompute import lock_user_for_write, recompute_user_season
from app.services.season_catalog import ensure_season_catalog
from app.services.seasons import season_by_year
from scripts.backfill_places import backfill_places
from tests.services.places_support import WHEN, add_cities, add_entry, add_user

PARIS = (48.85, 2.35)
MILAN = (45.46, 9.19)
MADRID = (40.42, -3.70)


def body(point):
    return EntryCreate(
        consistency="normale", size="media", location="lavoro", lat=point[0], lng=point[1]
    )


def codes(session, user_id, year):
    season = season_by_year(session, year)
    return set(
        session.scalars(
            select(UserAchievement.code).where(
                UserAchievement.user_id == user_id, UserAchievement.season_id == season.id
            )
        )
    )


def test_the_third_country_unlocks_the_trophy_in_2027(svc_session):
    add_cities(svc_session)
    user = add_user(svc_session)

    first = svc.create_entry(svc_session, user.id, body(MILAN), WHEN)
    second = svc.create_entry(svc_session, user.id, body(PARIS), WHEN + dt.timedelta(days=1))
    assert "geo_world" not in {u.code for u in first.new_unlocks + second.new_unlocks}
    assert [t.progress.current for t in second.targets if t.code == "geo_world"] == [2]

    third = svc.create_entry(svc_session, user.id, body(MADRID), WHEN + dt.timedelta(days=2))

    assert "geo_world" in {u.code for u in third.new_unlocks}
    assert "geo_world" in codes(svc_session, user.id, 2027)
    assert "geo_world_8" not in codes(svc_session, user.id, 2027)


def test_the_same_country_twice_is_one_country(svc_session):
    add_cities(svc_session)
    user = add_user(svc_session)
    for n in range(4):
        svc.create_entry(svc_session, user.id, body(MILAN), WHEN + dt.timedelta(days=n))
    assert "geo_world" not in codes(svc_session, user.id, 2027)


def test_2026_results_do_not_change_with_places_resolved_or_backfilled(svc_session):
    add_cities(svc_session)
    user = add_user(svc_session)
    season = season_by_year(svc_session, 2026)
    ensure_season_catalog(svc_session, season)
    start = dt.datetime(2026, 5, 1, 9, tzinfo=dt.UTC)
    for n, point in enumerate([MILAN, PARIS, MADRID, MILAN]):
        add_entry(svc_session, user, start + dt.timedelta(days=n), lat=point[0], lng=point[1])

    def recompute():
        lock_user_for_write(svc_session, user.id)
        result = recompute_user_season(svc_session, user.id, season, start + dt.timedelta(days=30))
        return result.stats, set(result.new_unlocks), codes(svc_session, user.id, 2026)

    before = recompute()
    backfill_places(svc_session.get_bind())
    svc_session.expire_all()
    assert {e.country_code for e in svc_session.scalars(select(PoopEntry))} == {"IT", "FR", "ES"}
    after = recompute()

    assert after[0] == before[0]
    assert after[2] == before[2]
    assert after[1] == set()
    assert "geo_world" not in after[2] and "geo_world_8" not in after[2]
