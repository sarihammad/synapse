"""Application configuration via Pydantic settings."""
from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import AnyHttpUrl, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Repository-wide configuration."""

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=True)

    ENV: Literal["dev", "test", "prod"] = "dev"

    DATABASE_URL: str = "sqlite+pysqlite:///./synapse.db"
    REDIS_URL: str = "redis://localhost:6379/0"

    KAFKA_BOOTSTRAP_SERVERS: str = "localhost:9092"
    KAFKA_INGEST_TOPIC: str = "synapse.events.ingest"

    EMBEDDING_MODEL_NAME: str = "text-embedding-3-small"
    LLM_MODEL_NAME: str = "gpt-4o"
    OPENAI_API_KEY: str | None = None

    BACKEND_CORS_ORIGINS: list[AnyHttpUrl] = Field(default_factory=list)


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()


settings = get_settings()
