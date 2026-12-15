import re
from functools import lru_cache

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Telegram allows 1-256 of these in secret_token; short secrets are too guessable to be worth it.
_WEBHOOK_SECRET = re.compile(r"[A-Za-z0-9_-]{16,256}")


class ApiSettings(BaseSettings):
    """HTTP-layer config: no DATABASE_URL so the app can be built before the DB is reachable."""

    # A rejected secret must not be echoed back in the validation error (it ends up in logs).
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", env_ignore_empty=True, hide_input_in_errors=True
    )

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
    # Mounts POST /telegram/webhook only when set; Telegram echoes it in a header on every update.
    TELEGRAM_WEBHOOK_SECRET: SecretStr | None = None
    # Public https URL of that route; the bot registers it with setWebhook when it starts.
    TELEGRAM_WEBHOOK_URL: str | None = Field(default=None, pattern=r"^https://\S+$")

    @field_validator("TELEGRAM_WEBHOOK_SECRET")
    @classmethod
    def _webhook_secret_shape(cls, v: SecretStr | None) -> SecretStr | None:
        if v is not None and not _WEBHOOK_SECRET.fullmatch(v.get_secret_value()):
            raise ValueError("must be 16-256 characters of A-Z a-z 0-9 _ -")
        return v

    @property
    def is_dev(self) -> bool:
        return self.ENV == "dev"


class Settings(ApiSettings):
    DATABASE_URL: str
    SOURCE_DATABASE_URL: str | None = None
    # Delivery tries per outbox row before it is parked as failed (it is never deleted).
    BOT_OUTBOX_MAX_ATTEMPTS: int = Field(default=8, ge=1, le=100)
    BOT_OUTBOX_BATCH_SIZE: int = Field(default=10, ge=1, le=50)
    BOT_OUTBOX_POLL_INTERVAL_S: float = Field(default=2.0, gt=0, le=60)


@lru_cache
def get_settings() -> Settings:
    return Settings()


@lru_cache
def get_api_settings() -> ApiSettings:
    return ApiSettings()
