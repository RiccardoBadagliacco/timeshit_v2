"""Seeding and fixtures shared by the Wall of WC tests."""

from fastapi.testclient import TestClient

from app.db import get_session
from app.main import create_app
from app.routes.deps_time import get_now
from tests.api.bulletin_support import at, log
from tests.auth.helpers import FakeChecker, make_settings

ADMIN_TG = 9001
SMALL_FLOOR = 3

__all__ = ["ADMIN_TG", "SMALL_FLOOR", "at", "build_client", "entry_of", "log", "podium_of"]


def build_client(session, clock, *, member: bool = True, **settings: object) -> TestClient:
    app = create_app(make_settings(**settings), membership_checker=FakeChecker(member))
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_now] = clock
    return TestClient(app)


def podium_of(body: dict, code: str) -> list[tuple[int, list[str]]]:
    """[(rank, [first names])] of one award, whatever category holds it."""
    for category in body["categories"]:
        for award in category["awards"]:
            if award["code"] == code:
                return [
                    (place["rank"], [e["user"]["first_name"] for e in place["entries"]])
                    for place in award["podium"]
                ]
    raise AssertionError(f"award {code} not in the response")


def entry_of(body: dict, code: str, first_name: str) -> dict:
    for category in body["categories"]:
        for award in category["awards"]:
            if award["code"] == code:
                for place in award["podium"]:
                    for entry in place["entries"]:
                        if entry["user"]["first_name"] == first_name:
                            return entry
    raise AssertionError(f"{first_name} has no place in {code}")
