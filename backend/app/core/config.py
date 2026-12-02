from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration comes from environment variables / .env (never hard-coded)."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "FitForge API"
    environment: Literal["local", "test", "production"] = "local"
    debug: bool = False

    # Database — local Postgres or Neon. Use the postgresql+asyncpg:// scheme.
    # For Neon append ?ssl=require (asyncpg does not understand sslmode=).
    database_url: str = "postgresql+asyncpg://fit:fit@localhost:5432/fitness"
    # Neon's pooled endpoint (PgBouncer, transaction mode) cannot use prepared statements.
    db_disable_prepared_statements: bool = False
    db_pool_size: int = 5

    redis_url: str = "redis://localhost:6379/0"

    # Auth
    jwt_secret: str = "change-me-in-.env-use-openssl-rand-hex-32"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 14
    cookie_secure: bool = False  # True in production (HTTPS)
    cors_origins: list[str] = ["http://localhost:5173"]

    # AI — "mock" works with no key so the whole app is usable offline.
    ai_provider: Literal["mock", "openai", "gemini"] = "mock"
    openai_api_key: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4.1-mini"
    openai_vision_model: str = "gpt-4.1-mini"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash"
    ai_timeout_seconds: float = 60.0
    ai_daily_request_limit: int = 60  # per user, enforced via Redis

    upload_max_bytes: int = 6 * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
