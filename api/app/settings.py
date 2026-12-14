from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "postgresql+psycopg://pooplog:pooplog@127.0.0.1:5432/pooplog"
    ENV: str = "dev"
    TELEGRAM_BOT_TOKEN: str | None = None
    WEBAPP_ORIGIN: str | None = None
    SOURCE_DATABASE_URL: str | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
