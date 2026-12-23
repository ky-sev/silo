"""Centralized typed application settings backed by pydantic-settings."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(_ROOT_ENV, ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+psycopg://silo:silo@localhost:5432/silo"
    cors_origins: str = "http://localhost:4200,http://127.0.0.1:4200,http://localhost:8501"
    auto_create_schema: bool = True

    openai_base_url: str = "http://localhost:11434/v1"
    openai_api_key: str = "not-needed"
    copilotkit_agent_model: str = "llama3.2:3b"

    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_base_url: str = "http://localhost:3000"
    langfuse_public_url: str = "http://localhost:3000"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
