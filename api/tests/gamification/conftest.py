import pytest

from app.gamification.config import SeasonConfig, load_season_config


@pytest.fixture
def cfg26() -> SeasonConfig:
    return load_season_config(2026)


@pytest.fixture
def cfg27() -> SeasonConfig:
    return load_season_config(2027)
