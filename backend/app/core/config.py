from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables with safe defaults."""

    app_name: str = "ChronicCare Research Prototype"
    app_version: str = "0.1.0"
    protocol_version: str = "1.0"
    environment: str = "development"
    debug: bool = False
    log_level: str = "INFO"
    api_prefix: str = "/api/v1"
    database_url: str = "postgresql+psycopg://chroniccare:chroniccare@localhost:5433/chroniccare"

    model_config = SettingsConfigDict(
        env_prefix="CHRONICCARE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
