import dataclasses
from collections.abc import Callable, Iterator
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event
from sqlalchemy.orm import Session

from app.awards import seasons as award_seasons
from app.db import get_session
from app.main import create_app
from app.models import AppUser, PoopEntry, UserSeasonStats
from app.routes.deps_time import get_now
from app.services.seasons import season_by_year
from tests.api.wall_support import ADMIN_TG, SMALL_FLOOR, build_client
from tests.auth.helpers import FakeChecker, make_init_data, make_settings, tma
from tests.models.conftest import migrated_engine, migrated_session  # noqa: F401

DEC_14_2026 = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
JAN_2_2027 = datetime(2027, 1, 2, 12, 0, tzinfo=UTC)


class Clock:
    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock(DEC_14_2026)


@pytest.fixture
def client(migrated_session: Session, clock: Clock) -> TestClient:  # noqa: F811
    app = create_app(make_settings(), membership_checker=FakeChecker(True))
    app.dependency_overrides[get_session] = lambda: migrated_session
    app.dependency_overrides[get_now] = clock
    return TestClient(app)


@pytest.fixture
def auth() -> Callable[..., dict[str, str]]:
    def _auth(telegram_id: int = 4242, **profile: str) -> dict[str, str]:
        user = {"id": telegram_id, "first_name": "Mario", "username": "mario", **profile}
        return tma(make_init_data(user=user))

    return _auth


@pytest.fixture
def make_user(migrated_session: Session) -> Callable[..., AppUser]:  # noqa: F811
    def _make(telegram_id: int, **fields: object) -> AppUser:
        user = AppUser(telegram_id=telegram_id, is_member=True, **fields)
        migrated_session.add(user)
        migrated_session.flush()
        return user

    return _make


@pytest.fixture
def add_entry(migrated_session: Session) -> Callable[..., PoopEntry]:  # noqa: F811
    def _add(
        user: AppUser, occurred_at: datetime, *, year: int = 2026, deleted: bool = False
    ) -> PoopEntry:
        entry = PoopEntry(
            user_id=user.id,
            season_id=season_by_year(migrated_session, year).id,
            occurred_at=occurred_at,
            consistency="normale",
            size="media",
            location="casa",
            xp_awarded=10,
            weight_g=180,
        )
        if deleted:
            entry.deleted_at = occurred_at
            entry.deleted_by = "user"
        migrated_session.add(entry)
        migrated_session.flush()
        return entry

    return _add


@pytest.fixture
def add_stats(migrated_session: Session) -> Callable[..., UserSeasonStats]:  # noqa: F811
    def _add(user: AppUser, year: int = 2026, **fields: object) -> UserSeasonStats:
        stats = UserSeasonStats(
            user_id=user.id, season_id=season_by_year(migrated_session, year).id, **fields
        )
        migrated_session.add(stats)
        migrated_session.flush()
        return stats

    return _add


@pytest.fixture
def sql_log(migrated_engine: Engine) -> Iterator[list[tuple[str, dict]]]:  # noqa: F811
    statements: list[tuple[str, dict]] = []

    def record(conn, cursor, statement, parameters, context, executemany):  # noqa: ANN001
        statements.append((statement, dict(parameters or {})))

    event.listen(migrated_engine, "before_cursor_execute", record)
    try:
        yield statements
    finally:
        event.remove(migrated_engine, "before_cursor_execute", record)


@pytest.fixture
def admin_client(migrated_session: Session, clock: Clock) -> TestClient:  # noqa: F811
    return build_client(migrated_session, clock, ADMIN_TELEGRAM_IDS=frozenset({ADMIN_TG}))


@pytest.fixture
def wall(admin_client: TestClient, auth: Callable[..., dict[str, str]]) -> Callable[..., dict]:
    def fetch(query: str = "") -> dict:
        response = admin_client.get(f"/wall{query}", headers=auth(ADMIN_TG))
        assert response.status_code == 200, response.text
        return response.json()

    return fetch


@pytest.fixture
def small_floor(monkeypatch: pytest.MonkeyPatch) -> int:
    """The 2026 award set with a floor of 3 logs, so synthetic data needs few rows per player."""
    published = award_seasons.SEASON_AWARDS[2026]
    monkeypatch.setitem(
        award_seasons.SEASON_AWARDS,
        2026,
        dataclasses.replace(published, min_logs_rates=SMALL_FLOOR),
    )
    return SMALL_FLOOR
