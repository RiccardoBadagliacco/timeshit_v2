from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.models import AppUser
from tests.api.social.support import ALICE_TG, BOB_TG, CAROL_TG, NOW, Member
from tests.api.test_entries_support import (
    Clock,
    add_member,
    build_app,
    shared_session_source,
)
from tests.services.dbsupport import migrated_scratch_db, rolled_back_session


@pytest.fixture(scope="session")
def social_engine(engine: Engine) -> Iterator[Engine]:
    with migrated_scratch_db(engine) as eng:
        yield eng


@pytest.fixture
def db(social_engine: Engine) -> Iterator[Session]:
    with rolled_back_session(social_engine) as session:
        yield session


@pytest.fixture
def clock() -> Clock:
    return Clock(NOW)


@pytest.fixture
def api_app(db: Session, clock: Clock):
    return build_app(shared_session_source(db), clock)


def member(client: TestClient, db: Session, telegram_id: int, name: str) -> Member:
    person = Member(client, telegram_id, add_member(db, telegram_id), name)
    user = db.get(AppUser, person.user_id)
    user.username, user.first_name, user.photo_url = (
        person.profile[k] for k in ("username", "first_name", "photo_url")
    )
    db.flush()
    return person


@pytest.fixture
def alice(api_app, db: Session) -> Member:
    return member(TestClient(api_app), db, ALICE_TG, "Alice")


@pytest.fixture
def bob(api_app, db: Session) -> Member:
    return member(TestClient(api_app), db, BOB_TG, "Bob")


@pytest.fixture
def carol(api_app, db: Session) -> Member:
    return member(TestClient(api_app), db, CAROL_TG, "Carol")
