from datetime import UTC, datetime

import pytest

from app.models import Season
from tests.api.conftest import DEC_14_2026, JAN_2_2027

SEASON_KEYS = {"year", "starts_at", "ends_at", "is_current", "is_writable", "has_data_for_me"}


def _by_year(body: list[dict]) -> dict[int, dict]:
    return {s["year"]: s for s in body}


def test_list_newest_first_and_exact_shape(client, auth, clock):
    response = client.get("/seasons", headers=auth())
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert [s["year"] for s in body][:2] == [2027, 2026]
    assert all(set(s) == SEASON_KEYS for s in body)
    assert _by_year(body)[2026] == {
        "year": 2026,
        "starts_at": "2025-12-31T23:00:00Z",
        "ends_at": "2026-12-31T23:00:00Z",
        "is_current": True,
        "is_writable": True,
        "has_data_for_me": False,
    }


@pytest.mark.parametrize(
    ("now", "current", "past"),
    [(DEC_14_2026, 2026, 2027), (JAN_2_2027, 2027, 2026)],
)
def test_current_flags_follow_the_date(client, auth, clock, now, current, past):
    clock.now = now
    seasons = _by_year(client.get("/seasons", headers=auth()).json())
    assert (seasons[current]["is_current"], seasons[current]["is_writable"]) == (True, True)
    assert (seasons[past]["is_current"], seasons[past]["is_writable"]) == (False, False)
    current_body = client.get("/seasons/current", headers=auth()).json()
    assert current_body == seasons[current]


def test_new_year_boundary_follows_rome(client, auth, clock):
    clock.now = datetime(2026, 12, 31, 22, 59, tzinfo=UTC)
    assert client.get("/seasons/current", headers=auth()).json()["year"] == 2026
    clock.now = datetime(2026, 12, 31, 23, 0, tzinfo=UTC)
    assert client.get("/seasons/current", headers=auth()).json()["year"] == 2027


def test_current_without_covering_season_is_404(client, auth, clock):
    clock.now = datetime(2030, 6, 1, tzinfo=UTC)
    response = client.get("/seasons/current", headers=auth())
    assert (response.status_code, response.json()) == (404, {"detail": "season_not_found"})
    listing = client.get("/seasons", headers=auth())
    assert listing.status_code == 200
    assert not any(s["is_current"] or s["is_writable"] for s in listing.json())


def test_has_data_for_me_is_per_user_and_ignores_deleted(client, auth, make_user, add_entry, clock):
    alice, bob = make_user(1001), make_user(1002)
    add_entry(alice, DEC_14_2026, year=2026)
    add_entry(bob, DEC_14_2026, year=2026, deleted=True)
    add_entry(bob, JAN_2_2027, year=2027)

    mine = _by_year(client.get("/seasons", headers=auth(1001)).json())
    assert (mine[2026]["has_data_for_me"], mine[2027]["has_data_for_me"]) == (True, False)
    theirs = _by_year(client.get("/seasons", headers=auth(1002)).json())
    assert (theirs[2026]["has_data_for_me"], theirs[2027]["has_data_for_me"]) == (False, True)
    assert client.get("/seasons/current", headers=auth(1001)).json()["has_data_for_me"] is True
    clock.now = JAN_2_2027
    assert client.get("/seasons/current", headers=auth(1001)).json()["has_data_for_me"] is False


def test_extra_season_in_db_is_listed(client, auth, migrated_session):
    migrated_session.add(
        Season(
            year=2028,
            starts_at=datetime(2027, 12, 31, 23, tzinfo=UTC),
            ends_at=datetime(2028, 12, 31, 23, tzinfo=UTC),
            status="archived",
        )
    )
    migrated_session.flush()
    years = [s["year"] for s in client.get("/seasons", headers=auth()).json()]
    assert years[:3] == [2028, 2027, 2026]


@pytest.mark.parametrize("path", ["/seasons", "/seasons/current"])
def test_requires_auth(client, path):
    response = client.get(path)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "tma"
    assert client.get(path, headers={"Authorization": "tma garbage"}).status_code == 401
