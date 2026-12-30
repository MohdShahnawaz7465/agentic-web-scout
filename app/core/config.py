"""Agentic Web Scout — Pydantic v2 configuration and structured logging."""

import logging

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "Agentic Web Scout"
    VERSION: str = "0.2.0"
    API_V1_PREFIX: str = "/api/v1"

    # Security & network guardrails
    ALLOWED_ORIGINS: str = (
        "https://agentic-web-scout.vercel.app,"
        "http://localhost:8000,"
        "http://127.0.0.1:8000,"
        "http://localhost:3000"
    )
    REQUEST_TIMEOUT_SECONDS: int = 15
    MAX_SCRAPE_CONCURRENCY: int = 5
    MAX_TARGET_URLS: int = 5
    MAX_RESPONSE_BYTES: int = 2 * 1024 * 1024  # 2 MiB max downloaded body per page
    MAX_REDIRECTS: int = 3
    RATE_LIMIT_PER_MINUTE: int = 60
    LOG_LEVEL: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=True,
        extra="ignore",
    )

    @property
    def allowed_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",") if origin.strip()]


settings = Settings()


def configure_logging() -> None:
    """Configures structured root logging once."""
    root = logging.getLogger()
    if root.handlers:
        root.setLevel(settings.LOG_LEVEL.upper())
        return
    logging.basicConfig(
        level=settings.LOG_LEVEL.upper(),
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
