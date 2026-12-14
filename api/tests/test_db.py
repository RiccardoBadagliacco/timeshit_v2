import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from app.db import make_engine

DIVIDE = "SELECT CAST(:a AS integer) / CAST(:b AS integer)"


def test_db_session_select_one(db_session):
    assert db_session.execute(text("SELECT 1")).scalar() == 1


def _failure(url: str, factory) -> str:
    eng = factory(url)
    try:
        with eng.connect() as conn, pytest.raises(DBAPIError) as exc:
            conn.execute(text(DIVIDE), {"a": 987654, "b": 0})
        return str(exc.value)
    finally:
        eng.dispose()


def test_make_engine_keeps_bound_values_out_of_errors(pg_url):
    assert "987654" in _failure(pg_url, create_engine)
    assert "987654" not in _failure(pg_url, make_engine)
