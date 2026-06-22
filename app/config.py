"""
Aegis-Router — Central Configuration
Reads from environment variables and .env file with sensible defaults.
"""

# pyrefly: ignore [missing-import]
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment / .env file."""

    # ── Gateway Security ────────────────────────────────────────
    gateway_api_key: str = "aegis-default-secret-key"

    # ── OpenAI Cloud Lane ───────────────────────────────────────
    openai_api_key: str = ""
    cloud_model: str = "gpt-4o-mini"

    # ── Redis Cache ─────────────────────────────────────────────
    redis_host: str = "localhost"
    redis_port: int = 6379
    cache_ttl: int = 3600  # seconds

    # ── Ollama Local Lane ───────────────────────────────────────
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "gemma2:2b"

    # ── Semantic Router ─────────────────────────────────────────
    similarity_threshold: float = 0.85
    embedding_model: str = "all-MiniLM-L6-v2"

    # ── Server ──────────────────────────────────────────────────
    app_name: str = "Aegis-Router"
    app_version: str = "1.0.0"
    debug: bool = False

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }


@lru_cache()
def get_settings() -> Settings:
    """Cached singleton — settings are loaded once and reused."""
    return Settings()
