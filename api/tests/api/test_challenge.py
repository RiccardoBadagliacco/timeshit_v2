import datetime as dt

import pytest
from sqlalchemy import func, select

from app.models import ChallengeMember, ChallengeWeek
from app.services import challenge as svc
from tests.services.challenge_support import at

TELEGRAM_ID = 4242
OTHER_TELEGRAM_IDS = (7_000_101, 7_000_102, 7_000_103)
DAY = dt.timedelta(days=1)
MONDAY = dt.date(2026, 12, 14)

TOP_KEYS = {"week_start", "week_end", "kind", "status", "title", "rule", "teams", "winner"}
TEAM_KEYS = {"key", "name", "score", "size", "mine"}


@pytest.fixture
def players(make_user, add_entry):
    """The caller and three others; 4242 logs early, the last one late, so the split is 2 v 2."""
    users = [make_user(TELEGRAM_ID, first_name="Mario")] + [
        make_user(tg, first_name=f"P{i}") for i, tg in enumerate(OTHER_TELEGRAM_IDS)
    ]
    for user, hour in zip(users, (6, 7, 22, 23), strict=True):
        for i in range(3):
            add_entry(user, at(MONDAY - (20 - i) * DAY, hour))
    return users


def test_reads_need_authentication(client):
    for url in (
        "/challenge",
        "/challenge?season=2026",
        "/challenge/weeks",
        "/challenge/weeks?season=2026",
    ):
        response = client.get(url)
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "tma"


def test_no_challenge_without_two_players(client, auth, make_user, add_entry):
    me = make_user(TELEGRAM_ID)
    assert client.get("/challenge", headers=auth()).json() is None
    add_entry(me, at(MONDAY - 2 * DAY, 9))
    response = client.get("/challenge", headers=auth())
    assert response.status_code == 200
    assert response.json() is None


def test_current_week_of_the_running_season(client, auth, players, add_entry):
    add_entry(players[0], at(MONDAY, 15))
    add_entry(players[0], at(MONDAY, 3))
    add_entry(players[0], at(MONDAY, 9))
    add_entry(players[2], at(MONDAY, 9))
    add_entry(players[3], at(MONDAY, 10, 30))

    response = client.get("/challenge", headers=auth())

    assert response.status_code == 200
    body = response.json()
    assert set(body) == TOP_KEYS
    assert all(set(team) == TEAM_KEYS for team in body["teams"])
    assert body["week_start"] == "2026-12-14"
    assert body["week_end"] == "2026-12-20"
    assert (body["kind"], body["status"], body["winner"]) == ("fasce", "active", None)
    assert body["title"] == "Sfida della settimana"
    assert body["rule"] == "Vince chi registra più log fuori dalla propria fascia oraria."
    assert body["teams"] == [
        {"key": "a", "name": "Squadra Mattinieri", "score": 2, "size": 2, "mine": True},
        {"key": "b", "name": "Squadra Nottambuli", "score": 2, "size": 2, "mine": False},
    ]


def test_somebody_on_the_other_team_sees_it_as_theirs(client, auth, players):
    body = client.get("/challenge", headers=auth(OTHER_TELEGRAM_IDS[2])).json()

    assert [t["mine"] for t in body["teams"]] == [False, True]


def test_a_player_outside_the_challenge_sees_no_team_as_theirs(client, auth, players, make_user):
    make_user(555_000)

    body = client.get("/challenge", headers=auth(555_000)).json()

    assert [t["mine"] for t in body["teams"]] == [False, False]
    assert [t["size"] for t in body["teams"]] == [2, 2]


def test_output_carries_no_internal_or_telegram_ids(client, auth, players):
    response = client.get("/challenge", headers=auth())

    for telegram_id in (TELEGRAM_ID, *OTHER_TELEGRAM_IDS):
        assert str(telegram_id) not in response.text
    body = response.json()
    forbidden = {"id", "user_id", "telegram_id", "handle", "season_id", "week_id", "username"}
    assert not forbidden & set(body)
    assert all(not forbidden & set(team) for team in body["teams"])


def test_the_first_read_persists_the_week_and_the_teams(client, auth, players, migrated_session):
    client.get("/challenge", headers=auth())
    client.get("/challenge", headers=auth())

    assert migrated_session.scalar(select(func.count()).select_from(ChallengeWeek)) == 1
    assert migrated_session.scalar(select(func.count()).select_from(ChallengeMember)) == 4


def test_a_future_season_is_null_and_untouched(client, auth, players, migrated_session):
    response = client.get("/challenge?season=2027", headers=auth())

    assert response.status_code == 200
    assert response.json() is None
    assert client.get("/challenge/weeks?season=2027", headers=auth()).json() == []
    assert migrated_session.scalar(select(func.count()).select_from(ChallengeWeek)) == 0


def test_unknown_season_is_404(client, auth):
    for url in ("/challenge?season=2030", "/challenge/weeks?season=2030"):
        response = client.get(url, headers=auth())
        assert response.status_code == 404
        assert response.json() == {"detail": "season_not_found"}


def test_season_param_is_validated(client, auth):
    assert client.get("/challenge?season=abc", headers=auth()).status_code == 422
    assert client.get("/challenge/weeks?season=1", headers=auth()).status_code == 422


def test_an_archived_season_is_read_only(client, auth, clock, players, migrated_session):
    client.get("/challenge", headers=auth())
    clock.now = at(dt.date(2027, 3, 10))
    before = migrated_session.scalar(select(func.count()).select_from(ChallengeWeek))

    archived = client.get("/challenge?season=2026", headers=auth())
    weeks = client.get("/challenge/weeks?season=2026", headers=auth())

    assert archived.status_code == 200
    assert archived.json()["week_start"] == "2026-12-14"
    assert archived.json()["status"] == "closed"
    assert weeks.json() == []
    assert migrated_session.scalar(select(func.count()).select_from(ChallengeWeek)) == before


def test_an_archived_season_with_no_week_stays_empty(
    client, auth, clock, players, migrated_session
):
    clock.now = at(dt.date(2027, 3, 10))

    assert client.get("/challenge?season=2026", headers=auth()).json() is None
    assert migrated_session.scalar(select(func.count()).select_from(ChallengeWeek)) == 0


def test_weeks_are_the_closed_ones_newest_first(
    client, auth, clock, players, add_entry, migrated_session
):
    add_entry(players[0], at(MONDAY + DAY, 15))
    add_entry(players[2], at(MONDAY + DAY, 8))
    add_entry(players[3], at(MONDAY + DAY, 9))
    assert client.get("/challenge/weeks", headers=auth()).json() == []
    client.get("/challenge", headers=auth())
    assert client.get("/challenge/weeks", headers=auth()).json() == []

    svc.rollover(migrated_session, at(MONDAY + 7 * DAY, 0, 5))
    clock.now = at(MONDAY + 7 * DAY, 10)

    weeks = client.get("/challenge/weeks", headers=auth()).json()

    assert len(weeks) == 1
    assert set(weeks[0]) == TOP_KEYS
    assert weeks[0]["status"] == "closed"
    assert weeks[0]["winner"] == "b"
    assert [(t["score"], t["size"], t["mine"]) for t in weeks[0]["teams"]] == [
        (1, 2, True),
        (2, 2, False),
    ]
    current = client.get("/challenge", headers=auth()).json()
    assert current["week_start"] == "2026-12-21"
    assert current["status"] == "active"
