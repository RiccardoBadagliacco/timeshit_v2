import datetime as dt
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from alembic import command
from app.settings import get_settings

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"

# telegram_id is BIGINT here (legacy uses INTEGER) so the fixture can exercise ids > 2^31.
LEGACY_DDL = """
CREATE TABLE "user" (
    id SERIAL PRIMARY KEY,
    telegram_id BIGINT NOT NULL,
    first_name VARCHAR,
    username VARCHAR,
    xp INTEGER NOT NULL DEFAULT 0,
    last_poop_at TIMESTAMP,
    streak_days INTEGER NOT NULL DEFAULT 0,
    last_streak_date DATE,
    total_poops INTEGER,
    longest_streak INTEGER,
    created_at TIMESTAMP,
    updated_at TIMESTAMP,
    photo_url TEXT,
    photo_file_id TEXT
);
CREATE TABLE poopentry (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES "user"(id),
    consistency VARCHAR NOT NULL,
    size VARCHAR NOT NULL,
    location VARCHAR NOT NULL,
    note VARCHAR,
    xp_awarded INTEGER NOT NULL,
    created_at TIMESTAMP NOT NULL,
    lat DOUBLE PRECISION,
    lng DOUBLE PRECISION,
    accuracy INTEGER
);
CREATE TABLE achievement (
    id VARCHAR PRIMARY KEY,
    title VARCHAR NOT NULL,
    emoji VARCHAR NOT NULL,
    description VARCHAR,
    created_at TIMESTAMP NOT NULL,
    year INTEGER,
    hidden BOOLEAN NOT NULL DEFAULT false
);
CREATE TABLE userachievement (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES "user"(id),
    achievement_id VARCHAR NOT NULL,
    unlocked_at TIMESTAMP NOT NULL
);
CREATE TABLE userstats (id SERIAL PRIMARY KEY, user_id INTEGER);
"""


@contextmanager
def _scratch_database(engine: Engine, prefix: str) -> Iterator[str]:
    name = f"{prefix}_{uuid.uuid4().hex[:12]}"
    admin = engine.execution_options(isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    try:
        yield make_url(engine.url).set(database=name).render_as_string(hide_password=False)
    finally:
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))


@pytest.fixture(scope="session")
def v3_engine(engine: Engine) -> Iterator[Engine]:
    with _scratch_database(engine, "v3") as url:
        with pytest.MonkeyPatch.context() as mp:
            mp.setenv("DATABASE_URL", url)
            get_settings.cache_clear()
            try:
                command.upgrade(Config(str(ALEMBIC_INI)), "head")
            finally:
                get_settings.cache_clear()
        get_settings.cache_clear()
        eng = create_engine(url)
        try:
            yield eng
        finally:
            eng.dispose()


@pytest.fixture
def target(v3_engine: Engine) -> Iterator[Session]:
    connection = v3_engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture(scope="session")
def legacy_engine(engine: Engine) -> Iterator[Engine]:
    with _scratch_database(engine, "legacy") as url:
        eng = create_engine(url)
        with eng.begin() as conn:
            conn.exec_driver_sql(LEGACY_DDL)
        try:
            yield eng
        finally:
            eng.dispose()


class LegacyDB:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def _insert(self, table: str, row: dict[str, Any]) -> int:
        cols = ", ".join(row)
        params = ", ".join(f":{k}" for k in row)
        with self.engine.begin() as conn:
            return conn.execute(
                text(f'INSERT INTO "{table}" ({cols}) VALUES ({params}) RETURNING id'), row
            ).scalar_one()

    def user(self, telegram_id: int, **kw: Any) -> int:
        row = {"telegram_id": telegram_id, "first_name": "Tizio", "username": "tizio"} | kw
        return self._insert("user", row)

    def entry(self, user_id: int, at: dt.datetime, **kw: Any) -> int:
        row = {
            "user_id": user_id,
            "consistency": "normal",
            "size": "M",
            "location": "work",
            "xp_awarded": 50,
            "created_at": at,
        } | kw
        return self._insert("poopentry", row)

    def achievement(self, code: str, year: int = 2026) -> None:
        with self.engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO achievement (id, title, emoji, created_at, year) "
                    "VALUES (:id, 't', 'e', now(), :y) ON CONFLICT DO NOTHING"
                ),
                {"id": code, "y": year},
            )

    def unlock(self, user_id: int, code: str, at: dt.datetime) -> int:
        self.achievement(code)
        return self._insert(
            "userachievement", {"user_id": user_id, "achievement_id": code, "unlocked_at": at}
        )

    def execute(self, sql: str, **params: Any) -> None:
        with self.engine.begin() as conn:
            conn.execute(text(sql), params)


@pytest.fixture
def legacy(legacy_engine: Engine) -> Iterator[LegacyDB]:
    with legacy_engine.begin() as conn:
        conn.exec_driver_sql(
            'TRUNCATE userachievement, achievement, poopentry, "user", userstats '
            "RESTART IDENTITY CASCADE"
        )
    yield LegacyDB(legacy_engine)
