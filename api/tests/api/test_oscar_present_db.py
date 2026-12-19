"""A whole ceremony over the socket with the real award code on a real database."""

from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.oscar.runtime import OscarConfig, OscarRuntime
from app.oscar.show import make_loader
from tests.api.wall_support import at, log
from tests.auth.helpers import ORIGIN, FakeChecker, make_settings
from tests.oscar.conftest import Stage
from tests.oscar.ws_support import Tracked


class SessionSpy:
    def __init__(self, session) -> None:
        self.session = session
        self.opened = 0
        self.open_now = 0

    @contextmanager
    def __call__(self) -> Iterator:
        self.opened += 1
        self.open_now += 1
        try:
            yield self.session
        finally:
            self.open_now -= 1


@pytest.fixture
def spy(migrated_session) -> SessionSpy:
    return SessionSpy(migrated_session)


@pytest.fixture
def stage(spy) -> Iterator[Stage]:
    with ExitStack() as stack:
        app = create_app(make_settings(), membership_checker=FakeChecker(True))
        app.state.oscar = OscarRuntime(
            allowed_origins=frozenset({ORIGIN}),
            loader=make_loader(spy),
            config=OscarConfig(hello_timeout_s=0.5),
        )
        client = stack.enter_context(TestClient(Tracked(app)))
        yield Stage(client, app.state.oscar, stack, loader=None)


@pytest.fixture
def people(make_user, migrated_session):
    users = {
        name: make_user(7000 + n, first_name=name, photo_url=f"https://t.me/{name}.jpg")
        for n, name in enumerate(("Ann", "Bea", "Cleo", "Dan"), start=1)
    }
    for name, count in (("Ann", 5), ("Bea", 5), ("Cleo", 3), ("Dan", 1)):
        for n in range(count):
            log(migrated_session, users[name], at(2026, 12, 1, 8) + timedelta(minutes=7 * n))
    return users


def nominees_of(state: dict) -> dict[str, tuple]:
    return {n["name"]: (n["rank"], n["display"], n["winner"]) for n in state["show"]["nominees"]}


def test_a_tie_for_gold_is_presented_and_revealed_from_the_real_wall(stage, spy, people):
    regia, tv = stage.connect("regia", 1), stage.connect("tv", 2)
    ann = stage.connect("cam", people["Ann"].id, "Ann")
    bea = stage.connect("cam", people["Bea"].id, "Bea")
    dan = stage.connect("cam", people["Dan"].id, "Dan")
    stage.settle(regia)

    regia.send(type="present", season=2026, award="trono_oro")
    seen = stage.settle(regia)
    (full,) = [m for m in seen[regia.id] if m["type"] == "state"]
    assert nominees_of(full["state"]) == {
        "Ann": (1, "5", True),
        "Bea": (1, "5", True),
        "Cleo": (2, "3", False),
        "Dan": (3, "1", False),
    }
    (hidden,) = [m for m in seen[tv.id] if m["type"] == "state"]
    assert all(v == (None, None, False) for v in nominees_of(hidden["state"]).values())
    assert {m["category"] for c in (ann, bea, dan) for m in seen[c.id] if m["type"] == "cue"} == {
        "Trono d'Oro"
    }
    photo = {n["name"]: n["photo_url"] for n in full["state"]["show"]["nominees"]}
    assert photo["Ann"] == "https://t.me/Ann.jpg"

    regia.send(type="reveal")
    seen = stage.settle(regia)
    assert [m["type"] for m in seen[ann.id]] == ["onair", "win"]
    assert [m["type"] for m in seen[bea.id]] == ["onair", "win"]
    assert seen[dan.id] == [{"type": "cue", "kind": "clear"}]
    (revealed,) = [m for m in seen[tv.id] if m["type"] == "state"]
    assert nominees_of(revealed["state"])["Cleo"] == (2, "3", False)


def test_no_database_session_is_kept_between_commands(stage, spy, people):
    regia = stage.connect("regia", 1)
    stage.settle(regia)
    regia.send(type="present", season=2026, award="trono_oro")
    stage.settle(regia)
    assert (spy.opened, spy.open_now) == (1, 0)
    regia.send(type="present", season=2026, award="kg_totali")
    stage.settle(regia)
    assert (spy.opened, spy.open_now) == (2, 0)


@pytest.mark.parametrize(
    "season, award",
    [(2031, "trono_oro"), (2026, "no_such"), (2026, "orologio_svizzero"), (1999, "x")],
)
def test_what_cannot_be_presented_is_an_error_and_changes_nothing(
    stage, spy, people, season, award
):
    regia, tv = stage.connect("regia", 1), stage.connect("tv", 2)
    stage.settle(regia)
    regia.send(type="present", season=season, award=award)
    seen = stage.settle(regia)
    assert seen[regia.id] == [{"type": "error", "code": "award_unavailable"}]
    assert seen[tv.id] == []
    assert spy.open_now == 0 and stage.runtime.hub.scene == "idle"
