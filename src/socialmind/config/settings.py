"""Application configuration loaded from environment variables and .env files."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ModelProvider = Literal[
    "mock",
    "openai",
    "gemini",
    "deepseek",
    "anthropic",
    "ollama",
    "openai_compatible",
]


class Settings(BaseSettings):
    """Runtime settings for SocialMind Agent."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Storage paths
    data_dir: Path = Field(default=Path("./data"), alias="SOCIALMIND_DATA_DIR")
    db_path: Path = Field(
        default=Path("./data/processed/socialmind.db"),
        alias="SOCIALMIND_DB_PATH",
    )
    memory_dir: Path = Field(default=Path("./data/memory"), alias="SOCIALMIND_MEMORY_DIR")
    trace_dir: Path = Field(
        default=Path("./data/processed/traces"),
        alias="SOCIALMIND_TRACE_DIR",
    )
    skills_dir: Path = Field(default=Path("./skills"), alias="SOCIALMIND_SKILLS_DIR")

    # Model settings
    model_provider: ModelProvider = Field(default="mock", alias="SOCIALMIND_MODEL_PROVIDER")
    model_name: str = Field(default="mock-socialmind-v1", alias="SOCIALMIND_MODEL_NAME")
    model_temperature: float = Field(default=0.4, alias="SOCIALMIND_MODEL_TEMPERATURE")
    model_timeout_seconds: float = Field(default=60.0, alias="SOCIALMIND_MODEL_TIMEOUT_SECONDS")

    # Provider credentials (never hardcoded)
    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    gemini_api_key: str | None = Field(default=None, alias="GEMINI_API_KEY")
    deepseek_api_key: str | None = Field(default=None, alias="DEEPSEEK_API_KEY")
    anthropic_api_key: str | None = Field(default=None, alias="ANTHROPIC_API_KEY")
    openai_compatible_base_url: str | None = Field(
        default=None,
        alias="OPENAI_COMPATIBLE_BASE_URL",
    )
    openai_compatible_api_key: str | None = Field(
        default=None,
        alias="OPENAI_COMPATIBLE_API_KEY",
    )
    ollama_base_url: str = Field(default="http://localhost:11434", alias="OLLAMA_BASE_URL")

    # Privacy & context controls
    redact_before_cloud: bool = Field(default=True, alias="SOCIALMIND_REDACT_BEFORE_CLOUD")
    allow_cloud_send: bool = Field(default=False, alias="SOCIALMIND_ALLOW_CLOUD_SEND")
    max_context_tokens: int = Field(default=4000, alias="SOCIALMIND_MAX_CONTEXT_TOKENS")
    user_display_name: str = Field(default="Me", alias="SOCIALMIND_USER_DISPLAY_NAME")

    def ensure_directories(self) -> None:
        """Create required local directories if they do not exist."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        self.trace_dir.mkdir(parents=True, exist_ok=True)


def get_settings() -> Settings:
    """Return a freshly loaded Settings instance."""
    return Settings()
