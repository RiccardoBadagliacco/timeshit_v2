from collections.abc import Iterator

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from tests.services.dbsupport import migrated_scratch_db, rolled_back_session


@pytest.fixture(scope="session")
def svc_engine(engine: Engine) -> Iterator[Engine]:
    with migrated_scratch_db(engine) as eng:
        yield eng


@pytest.fixture
def svc_session(svc_engine: Engine) -> Iterator[Session]:
    with rolled_back_session(svc_engine) as session:
        yield session
