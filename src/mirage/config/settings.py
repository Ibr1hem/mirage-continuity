"""Environment-driven configuration shared by adapters, API, and CLI.

This module is infrastructure-adjacent, not domain: it reads environment
variables (spec section 51). The domain package must never import it
directly — only application services, model adapters, storage, and the
API/CLI layers may depend on it.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class MirageSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    mirage_env: str = "development"
    mirage_database_url: str = "sqlite:///./mirage.db"
    mirage_artifact_dir: str = "./artifacts"
    mirage_log_level: str = "INFO"

    anthropic_api_key: str | None = None
    mirage_cloud_model: str = "claude-sonnet-5"
    mirage_cloud_timeout_seconds: int = 60

    ollama_base_url: str = "http://localhost:11434"
    mirage_local_model: str = "qwen3:4b"
    mirage_local_timeout_seconds: int = 120

    mirage_max_plan_steps: int = 12
    mirage_max_model_turns: int = 20
    mirage_max_tool_calls: int = 15
    mirage_max_concurrent_experiments: int = 2
    mirage_dev_routes: bool = False
    mirage_e2e_mock_models: bool = False
    mirage_rate_limit_per_minute: int = 120

    @property
    def is_development(self) -> bool:
        return self.mirage_env.lower() == "development"


@lru_cache
def get_settings() -> MirageSettings:
    return MirageSettings()
