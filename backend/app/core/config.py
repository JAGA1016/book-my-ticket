from __future__ import annotations

from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Environment-driven configuration.

    Values come from environment variables and optional .env files.
    """

    model_config = SettingsConfigDict(
        env_file=(".env", "backend/.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # General
    environment: Literal["local", "dev", "staging", "prod"] = "local"

    # API metadata
    api_title: str = "BookMyTicket API"
    api_version: str = "0.1.0"

    # Database
    database_url: str | None = Field(
        default=None,
        description="SQLAlchemy database URL (e.g. postgresql+psycopg://user:pass@host:5432/db)",
    )

    # Auth (used in later phases)
    jwt_secret_key: str | None = None
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60


settings = Settings()

