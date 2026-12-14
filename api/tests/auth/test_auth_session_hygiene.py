import datetime as dt

from fastapi.testclient import TestClient
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db import get_session
from app.main import create_app
from app.models import WebSession
from app.security.rate_limit import TokenBucketLimiter
from tests.api.test_entries_support import per_request_sessions
from tests.auth.helpers import ORIGIN, SESSION_COOKIE, FakeChecker, make_settings, make_widget_data
from tests.services.dbsupport import migrated_scratch_db


class RowLockProbe:
    """Membership checker that reports whether web_session rows are locked while it runs."""

    def __init__(self, engine) -> None:
        self._engine = engine
        self.row_locked: bool | None = None

    def is_member(self, telegram_id: int) -> bool:
        with self._engine.connect() as conn:
            try:
                conn.execute(text("SELECT id FROM web_session FOR UPDATE NOWAIT"))
                self.row_locked = False
            except OperationalError:
                self.row_locked = True
        return True


def _login(web: TestClient) -> None:
    response = web.post(
        "/auth/telegram-widget", json=make_widget_data(), headers={"Origin": ORIGIN}
    )
    assert response.status_code == 200


def test_last_seen_row_lock_is_not_held_while_telegram_is_asked(engine):
    with migrated_scratch_db(engine) as eng:
        app = create_app(make_settings(), membership_checker=FakeChecker(True))
        app.dependency_overrides[get_session] = per_request_sessions(eng)
        web = TestClient(app, base_url="https://testserver")
        _login(web)
        with eng.begin() as conn:
            conn.execute(
                update(WebSession).values(last_seen_at=func.now() - dt.timedelta(minutes=10))
            )
        probe = RowLockProbe(eng)
        app.state.membership_checker = probe

        assert web.get("/me/whoami").status_code == 200

        assert probe.row_locked is False
        with Session(eng) as db:
            fresh = db.scalar(
                select(WebSession.last_seen_at > func.now() - dt.timedelta(minutes=1))
            )
        assert fresh is True


def test_last_seen_is_not_touched_when_membership_is_refused(engine):
    with migrated_scratch_db(engine) as eng:
        checker = FakeChecker(True)
        app = create_app(make_settings(), membership_checker=checker)
        app.dependency_overrides[get_session] = per_request_sessions(eng)
        web = TestClient(app, base_url="https://testserver")
        _login(web)
        with eng.begin() as conn:
            conn.execute(
                update(WebSession).values(last_seen_at=func.now() - dt.timedelta(minutes=10))
            )
        checker.result = False

        assert web.get("/me/whoami").status_code == 403

        with Session(eng) as db:
            stale = db.scalar(
                select(WebSession.last_seen_at < func.now() - dt.timedelta(minutes=9))
            )
        assert stale is True


def _active(auth_session) -> list[WebSession]:
    return list(
        auth_session.scalars(
            select(WebSession).where(WebSession.revoked_at.is_(None)).order_by(WebSession.id)
        )
    )


def test_at_most_ten_active_sessions_per_user_oldest_revoked(build_app, auth_session):
    app = build_app()
    app.state.login_limiter = TokenBucketLimiter(capacity=100, per_seconds=60)
    browsers = [TestClient(app, base_url="https://testserver") for _ in range(12)]
    for browser in browsers:
        _login(browser)

    active = _active(auth_session)
    assert len(active) == 10
    assert [b.get("/me/whoami").status_code for b in browsers] == [401] * 2 + [200] * 10
    total = auth_session.scalar(select(func.count()).select_from(WebSession))
    assert total == 12


def test_session_cap_is_per_user(build_app, auth_session):
    app = build_app()
    app.state.login_limiter = TokenBucketLimiter(capacity=100, per_seconds=60)
    others = [TestClient(app, base_url="https://testserver") for _ in range(3)]
    for index, browser in enumerate(others):
        response = browser.post(
            "/auth/telegram-widget",
            json=make_widget_data(user={"id": 9000 + index, "username": f"other{index}"}),
            headers={"Origin": ORIGIN},
        )
        assert response.status_code == 200
    mine = [TestClient(app, base_url="https://testserver") for _ in range(11)]
    for browser in mine:
        _login(browser)

    assert len(_active(auth_session)) == 10 + 3
    assert [b.get("/me/whoami").status_code for b in others] == [200] * 3
    assert mine[0].cookies.get(SESSION_COOKIE)
    assert mine[0].get("/me/whoami").status_code == 401
