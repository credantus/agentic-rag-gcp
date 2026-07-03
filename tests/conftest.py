"""Shared pytest fixtures. No network access is required to run this suite."""

from __future__ import annotations

from pathlib import Path

import pytest

from agentic_rag.config import Settings


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    """A ``Settings`` instance pointed at a throwaway temp directory.

    ``gemini_api_key`` is left blank on purpose: tests must never hit the
    network, so any code path that would call the real Gemini API is
    monkeypatched instead of relying on a real key.
    """
    return Settings(
        gemini_api_key="test-key",
        index_dir=tmp_path / ".index",
        corpus_dir=tmp_path / "corpus",
    )
