from functools import lru_cache
from typing import Literal

from pydantic import Field, PositiveInt
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "GitHub Engineering Analytics"
    app_version: str = "0.1.0"

    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_database: str = "github_analytics"
    mongodb_server_selection_timeout_ms: PositiveInt = 2000

    github_token: str | None = None
    api_key: str | None = None
    github_api_base_url: str = "https://api.github.com"
    github_api_version: str = "2026-03-10"
    github_retry_count: int = Field(default=4, ge=0, le=10)
    github_rate_limit_max_wait_seconds: float = Field(default=10.0, ge=0, le=300)

    pr_sync_max_records: int = Field(default=500, ge=1, le=5000)
    pr_sync_max_pages: int = Field(default=6, ge=1, le=51)
    pr_sync_detail_max_pages: int = Field(default=10, ge=1, le=20)

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
