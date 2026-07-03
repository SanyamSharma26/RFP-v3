"""Application configuration.

All configuration — including model names — is loaded from the environment
(.env) so models can be swapped without touching source code.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/ root (two levels up from this file: app/core/config.py -> backend/)
BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    # --- LLM / embeddings ---
    GOOGLE_API_KEY: str = ""
    LLM_MODEL: str = "gemini-3.5-flash"
    FALLBACK_LLM_MODEL: str = "gemini-3.1-flash-lite"  # used when primary hits 503/504
    EMBEDDING_MODEL: str = "models/gemini-embedding-001"

    # --- CORS ---
    CORS_ORIGINS: str = "http://localhost:8501"

    # --- Storage locations (relative to backend/ root) ---
    DATA_DIR: str = "data"
    UPLOADS_DIR: str = "uploads"

    # --- Retrieval / chunking ---
    CHUNK_SIZE: int = 1000
    CHUNK_OVERLAP: int = 150

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def data_path(self) -> Path:
        return BASE_DIR / self.DATA_DIR

    @property
    def uploads_path(self) -> Path:
        return BASE_DIR / self.UPLOADS_DIR

    @property
    def rfp_jobs_path(self) -> Path:
        return self.data_path / "rfp_jobs"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
