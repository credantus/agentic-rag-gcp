"""Application settings loaded from environment variables.

All settings are prefixed with ``AGRAG_`` (e.g. ``AGRAG_TOP_K=8``), except
``gemini_api_key`` which also accepts the bare ``GEMINI_API_KEY`` env var so
the free Gemini API key can be dropped in without renaming it.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for the agentic RAG pipeline."""

    model_config = SettingsConfigDict(env_prefix="AGRAG_", extra="ignore")

    gemini_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("AGRAG_GEMINI_API_KEY", "GEMINI_API_KEY"),
    )
    gemini_model: str = "gemini-2.0-flash"
    embed_model: str = "text-embedding-004"
    store_backend: Literal["faiss", "vertex"] = "faiss"
    index_dir: Path = Path(".index")
    corpus_dir: Path = Path("data/corpus")
    top_k: int = 6


@lru_cache
def get_settings() -> Settings:
    """Return a cached, process-wide ``Settings`` instance."""
    return Settings()
