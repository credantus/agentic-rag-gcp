"""Tests for the `grade_chunks` node (CRAG-style relevance grading)."""

from __future__ import annotations

from unittest.mock import MagicMock

from agentic_rag.config import Settings
from agentic_rag.graph import _make_grade_chunks_node
from agentic_rag.store import Chunk


def _chunk(i: int) -> Chunk:
    return Chunk(id=f"doc#{i}", text=f"chunk text {i}", source="doc")


def test_grade_chunks_keeps_only_relevant_chunks(settings: Settings, monkeypatch) -> None:
    # Two chunks: first graded relevant, second graded irrelevant.
    mock_complete = MagicMock(side_effect=["yes", "no"])
    monkeypatch.setattr("agentic_rag.graph.complete", mock_complete)

    grade_chunks = _make_grade_chunks_node(settings)
    result = grade_chunks({"question": "q", "chunks": [_chunk(0), _chunk(1)]})

    assert len(result["chunks"]) == 1
    assert result["chunks"][0].id == "doc#0"
    assert mock_complete.call_count == 2


def test_grade_chunks_drops_all_when_none_relevant(settings: Settings, monkeypatch) -> None:
    monkeypatch.setattr("agentic_rag.graph.complete", MagicMock(return_value="no"))

    grade_chunks = _make_grade_chunks_node(settings)
    result = grade_chunks({"question": "q", "chunks": [_chunk(0), _chunk(1), _chunk(2)]})

    assert result["chunks"] == []


def test_grade_chunks_keeps_all_when_all_relevant(settings: Settings, monkeypatch) -> None:
    monkeypatch.setattr("agentic_rag.graph.complete", MagicMock(return_value="yes"))

    grade_chunks = _make_grade_chunks_node(settings)
    chunks = [_chunk(0), _chunk(1)]
    result = grade_chunks({"question": "q", "chunks": chunks})

    assert len(result["chunks"]) == 2


def test_grade_chunks_handles_empty_chunk_list(settings: Settings, monkeypatch) -> None:
    mock_complete = MagicMock()
    monkeypatch.setattr("agentic_rag.graph.complete", mock_complete)

    grade_chunks = _make_grade_chunks_node(settings)
    result = grade_chunks({"question": "q", "chunks": []})

    assert result["chunks"] == []
    mock_complete.assert_not_called()


def test_grade_chunks_verdict_is_case_insensitive(settings: Settings, monkeypatch) -> None:
    monkeypatch.setattr("agentic_rag.graph.complete", MagicMock(return_value="  YES  "))

    grade_chunks = _make_grade_chunks_node(settings)
    result = grade_chunks({"question": "q", "chunks": [_chunk(0)]})

    assert len(result["chunks"]) == 1
