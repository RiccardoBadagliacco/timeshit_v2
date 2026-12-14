import uuid
from collections.abc import Callable, Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.db import get_session
from app.main import create_app
from app.models import Base
from app.settings import ApiSettings
from tests.auth.helpers import FakeChecker, make_settings


@pytest.fixture(scope="session")
def auth_engine(engine: Engine) -> Iterator[Engine]:
    name = f"auth_{uuid.uuid4().hex[:12]}"
    admin = engine.execution_options(isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    eng = create_engine(make_url(engine.url).set(database=name))
    Base.metadata.create_all(eng)
    try:
        yield eng
    finally:
        eng.dispose()
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))


@pytest.fixture
def auth_session(auth_engine: Engine) -> Iterator[Session]:
    connection = auth_engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def checker() -> FakeChecker:
    return FakeChecker(True)


@pytest.fixture
def build_app(auth_session: Session, checker: FakeChecker) -> Callable[..., FastAPI]:
    def _build(settings: ApiSettings | None = None, **kwargs: object) -> FastAPI:
        app = create_app(settings or make_settings(), membership_checker=checker, **kwargs)
        app.dependency_overrides[get_session] = lambda: auth_session
        return app

    return _build


@pytest.fixture
def client(build_app: Callable[..., FastAPI]) -> TestClient:
    return TestClient(build_app())


@pytest.fixture
def web(build_app: Callable[..., FastAPI]) -> TestClient:
    return TestClient(build_app(), base_url="https://testserver")
