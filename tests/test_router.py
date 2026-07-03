"""Tests for the `route` node's routing decision, with `llm.complete` mocked."""

from __future__ import annotations

from unittest.mock import MagicMock

from agentic_rag.config import Settings
from agentic_rag.graph import _make_route_node


def test_route_returns_rag_when_llm_says_rag(settings: Settings, monkeypatch) -> None:
    mock_complete = MagicMock(return_value="rag")
    monkeypatch.setattr("agentic_rag.graph.complete", mock_complete)

    route = _make_route_node(settings)
    result = route({"question": "How does PCI-DSS scope reduction work?"})

    assert result["route"] == "rag"
    mock_complete.assert_called_once()


def test_route_returns_direct_when_llm_says_direct(settings: Settings, monkeypatch) -> None:
    mock_complete = MagicMock(return_value="direct")
    monkeypatch.setattr("agentic_rag.graph.complete", mock_complete)

    route = _make_route_node(settings)
    result = route({"question": "Hi there!"})

    assert result["route"] == "direct"


def test_route_is_case_insensitive_and_trims_whitespace(settings: Settings, monkeypatch) -> None:
    monkeypatch.setattr("agentic_rag.graph.complete", MagicMock(return_value="  DIRECT  \n"))

    route = _make_route_node(settings)
    result = route({"question": "thanks!"})

    assert result["route"] == "direct"


def test_route_defaults_to_rag_on_unexpected_llm_output(settings: Settings, monkeypatch) -> None:
    # Any response that doesn't literally contain "direct" should fail safe
    # to "rag", since retrieving unnecessarily is cheaper than skipping
    # retrieval when it was actually needed.
    monkeypatch.setattr("agentic_rag.graph.complete", MagicMock(return_value="unsure"))

    route = _make_route_node(settings)
    result = route({"question": "What is idempotency in payment orchestration?"})

    assert result["route"] == "rag"


def test_route_node_is_timed(settings: Settings, monkeypatch) -> None:
    monkeypatch.setattr("agentic_rag.graph.complete", MagicMock(return_value="rag"))

    route = _make_route_node(settings)
    result = route({"question": "q", "trace": []})

    assert "trace" in result
    assert len(result["trace"]) == 1
    assert result["trace"][0].startswith("route:")
