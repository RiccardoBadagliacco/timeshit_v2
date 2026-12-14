import datetime as dt
import threading
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.gamification import compute_xp, load_season_config
from app.models import AchievementDef, AppUser, Outbox, PoopEntry, UserAchievement, UserSeasonStats
from app.services.entries import get_now
from tests.api.test_entries_support import (
    UTC,
    Actor,
    Clock,
    build_app,
    per_request_sessions,
    rendezvous,
)
from tests.services.dbsupport import migrated_scratch_db

NOW = dt.datetime(2027, 3, 10, 10, 0, tzinfo=UTC)
ENTRY_XP = compute_xp(load_season_config(2027), "normale", "media", "lavoro")


@pytest.fixture
def committed_engine(engine: Engine) -> Iterator[Engine]:
    with migrated_scratch_db(engine) as eng:
        yield eng


class _Race:
    """An app whose requests meet at a barrier before touching the DB, once `armed`."""

    def __init__(self, engine: Engine) -> None:
        self.clock = Clock(NOW)
        self.armed = threading.Event()
        self.app = build_app(per_request_sessions(engine), self.clock)
        meet = rendezvous(2)

        def synced_now() -> dt.datetime:
            if self.armed.is_set():
                meet()
            return self.clock.now

        self.app.dependency_overrides[get_now] = synced_now

    def actor(self, telegram_id: int) -> Actor:
        return Actor(TestClient(self.app), telegram_id)

    def fire(self, telegram_ids: list[int]) -> list[int]:
        actors = [self.actor(tid) for tid in telegram_ids]
        self.armed.set()
        with ThreadPoolExecutor(max_workers=len(actors)) as pool:
            return [f.result().status_code for f in [pool.submit(a.post) for a in actors]]


def test_two_first_posts_of_one_user_keep_stats_consistent(committed_engine):
    race = _Race(committed_engine)
    assert race.actor(3003).post().status_code == 201  # warms the shared season catalog up

    assert race.fire([1001, 1001]) == [201, 201]

    with Session(committed_engine) as s:
        user = s.scalars(select(AppUser).where(AppUser.telegram_id == 1001)).one()
        stats = s.scalars(select(UserSeasonStats).where(UserSeasonStats.user_id == user.id)).one()
        assert (stats.total, stats.xp) == (2, 2 * ENTRY_XP)
        first = s.scalars(
            select(UserAchievement).where(
                UserAchievement.code == "first", UserAchievement.user_id == user.id
            )
        ).all()
        assert len(first) == 1
        mine = s.scalars(select(PoopEntry).where(PoopEntry.user_id == user.id)).all()
        assert len(mine) == 2
        kinds = s.scalars(select(Outbox.kind)).all()
        assert kinds.count("entry_created") == 3


def test_two_posts_of_one_user_with_existing_stats_keep_stats_consistent(committed_engine):
    race = _Race(committed_engine)
    assert race.actor(1001).post().status_code == 201
    race.clock.now += dt.timedelta(hours=1)

    assert race.fire([1001, 1001]) == [201, 201]

    with Session(committed_engine) as s:
        stats = s.scalars(select(UserSeasonStats)).one()
        assert (stats.total, stats.xp) == (3, 3 * ENTRY_XP)
        assert s.scalar(select(func.count()).select_from(PoopEntry)) == 3
        codes = s.scalars(select(UserAchievement.code)).all()
        assert len(codes) == len(set(codes))


def test_first_posts_of_two_users_race_on_the_season_catalog(committed_engine):
    race = _Race(committed_engine)

    assert race.fire([1001, 2002]) == [201, 201]

    with Session(committed_engine) as s:
        assert s.scalar(select(func.count()).select_from(PoopEntry)) == 2
        assert s.scalar(select(func.count()).select_from(AchievementDef)) == len(
            load_season_config(2027).achievements
        )
        totals = sorted(t for (t,) in s.execute(select(UserSeasonStats.total)))
        assert totals == [1, 1]
