import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from alembic import command
from app.settings import get_settings

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


@contextmanager
def _scratch_database(engine: Engine) -> Iterator[str]:
    name = f"mig_{uuid.uuid4().hex[:12]}"
    admin = engine.execution_options(isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    try:
        yield make_url(engine.url).set(database=name).render_as_string(hide_password=False)
    finally:
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))


@contextmanager
def _alembic_config(url: str) -> Iterator[Config]:
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("DATABASE_URL", url)
        get_settings.cache_clear()
        try:
            yield Config(str(ALEMBIC_INI))
        finally:
            get_settings.cache_clear()
    get_settings.cache_clear()


@pytest.fixture
def scratch_db(engine: Engine) -> Iterator[tuple[str, Config]]:
    with _scratch_database(engine) as url, _alembic_config(url) as cfg:
        yield url, cfg


@pytest.fixture(scope="session")
def migrated_engine(engine: Engine) -> Iterator[Engine]:
    with _scratch_database(engine) as url:
        with _alembic_config(url) as cfg:
            command.upgrade(cfg, "head")
        eng = create_engine(url)
        try:
            yield eng
        finally:
            eng.dispose()


@pytest.fixture
def migrated_session(migrated_engine: Engine) -> Iterator[Session]:
    connection = migrated_engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()
