"""Application configuration.

Settings are loaded from environment variables (and an optional ``.env`` file)
via pydantic-settings. Never hardcode credentials in source code.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application configuration loaded from the environment."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env", "backend/.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    # AI Integration
    AI_ENABLED: bool = True
    AI_PROVIDER: str = "openai"
    AI_MODEL: str = "gpt-4o-mini"
    OPENAI_API_KEY: str = ""
    AI_REQUEST_TIMEOUT_SECONDS: int = 30
    AI_FALLBACK_ENABLED: bool = True
    APP_NAME: str = "RentMate"
    APP_ENV: Literal["development", "testing", "production"] = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    # Security
    SECRET_KEY: str = Field(
        default="dev-only-insecure-secret-change-me",
        description="Secret used to sign access tokens.",
    )
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Database
    DATABASE_URL: str = "postgresql+psycopg://rentmate:rentmate@localhost:5432/rentmate"

    # Redis (optional for Phase 1; used by rate limiting / jobs later)
    REDIS_URL: str = "redis://localhost:6379/0"

    # Email
    EMAIL_BACKEND: Literal["console", "smtp"] = "console"
    EMAIL_HOST: str = "smtp.example.com"
    EMAIL_PORT: int = 587
    EMAIL_USERNAME: str = ""
    EMAIL_PASSWORD: str = ""

    # File storage
    STORAGE_TYPE: Literal["local", "s3", "r2"] = "local"
    STORAGE_PATH: str = "./uploads"
    MAX_UPLOAD_SIZE_MB: int = 10

    # CORS
    CORS_ORIGINS: list[str] = [
        "http://localhost:8080",
        "http://127.0.0.1:8080",
    ]

    # Rate limiting
    RATE_LIMIT_PER_MINUTE: int = 60

    # Scheduler & Automated Reminders
    SCHEDULER_ENABLED: bool = False
    SCHEDULER_INTERVAL_SECONDS: int = 300
    SCHEDULER_LEASE_DURATION_SECONDS: int = 600
    REMINDER_DOCUMENT_WINDOWS_DAYS: list[int] = [30, 7, 0]
    REMINDER_OVERDUE_GRACE_PERIOD_DAYS: int = 0
    REMINDER_OVERDUE_COOLDOWN_DAYS: int = 7

    @property
    def is_testing(self) -> bool:
        return self.APP_ENV == "testing"


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (lru_cache avoids re-reading env)."""
    return Settings()


settings = get_settings()
