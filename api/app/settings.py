from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class ApiSettings(BaseSettings):
    """HTTP-layer config: no DATABASE_URL so the app can be built before the DB is reachable."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    # Fail-closed: anything but an explicit "dev" gets production rules (docs off, strict config).
    ENV: str = "production"
    TELEGRAM_BOT_TOKEN: SecretStr | None = None
    TELEGRAM_GROUP_CHAT_ID: int | None = None
    WEBAPP_ORIGIN: str | None = None
    DEV_AUTH_TELEGRAM_ID: int | None = None
    AUTH_MAX_AGE_S: int = Field(default=86400, gt=0, le=7 * 86400)
    # The Login Widget payload is replayable until it expires and, unlike initData, is minted
    # right before the POST, so it gets a much tighter window than AUTH_MAX_AGE_S.
    WIDGET_MAX_AGE_S: int = Field(default=600, gt=0, le=900)
    SESSION_TTL_S: int = Field(default=7 * 86400, ge=300, le=30 * 86400)
    TELEGRAM_BOT_USERNAME: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_]{5,32}$")
    COOKIE_SECURE: bool = True

    @property
    def is_dev(self) -> bool:
        return self.ENV == "dev"


class Settings(ApiSettings):
    DATABASE_URL: str
    SOURCE_DATABASE_URL: str | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()


@lru_cache
def get_api_settings() -> ApiSettings:
    return ApiSettings()
