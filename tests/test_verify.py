"""Tests for the `verify` node (self-check faithfulness) and its retry routing."""

from __future__ import annotations

import json
from unittest.mock import MagicMock

from agentic_rag.config import Settings
from agentic_rag.graph import _make_verify_node, _verify_decision


def test_verify_passes_when_faithful(settings: Settings, monkeypatch) -> None:
    payload = json.dumps({"faithful": True, "issues": []})
    monkeypatch.setattr("agentic_rag.graph.complete", MagicMock(return_value=payload))

    verify = _make_verify_node(settings)
    result = verify({"question": "q", "draft": "answer [doc]", "chunks": [], "retries": 0})

    assert result["verdict"] == "pass"
    assert result["retries"] == 0


def test_verify_fails_and_increments_retries_with_issues(settings: Settings, monkeypatch) -> None:
    payload = json.dumps({"faithful": False, "issues": ["missing citation", "unsupported claim"]})
    monkeypatch.setattr("agentic_rag.graph.complete", MagicMock(return_value=payload))

    verify = _make_verify_node(settings)
    result = verify({"question": "q", "draft": "answer", "chunks": [], "retries": 0})

    assert result["verdict"] == "missing citation; unsupported claim"
    assert result["retries"] == 1


def test_verify_calls_llm_in_json_mode(settings: Settings, monkeypatch) -> None:
    mock_complete = MagicMock(return_value=json.dumps({"faithful": True, "issues": []}))
    monkeypatch.setattr("agentic_rag.graph.complete", mock_complete)

    verify = _make_verify_node(settings)
    verify({"question": "q", "draft": "answer", "chunks": [], "retries": 0})

    _, kwargs = mock_complete.call_args
    assert kwargs.get("json_mode") is True


def test_verify_treats_malformed_json_as_unfaithful(settings: Settings, monkeypatch) -> None:
    monkeypatch.setattr("agentic_rag.graph.complete", MagicMock(return_value="not json at all"))

    verify = _make_verify_node(settings)
    result = verify({"question": "q", "draft": "answer", "chunks": [], "retries": 0})

    assert result["verdict"] != "pass"
    assert result["retries"] == 1


def test_verify_defaults_issues_to_unfaithful_label_when_empty(
    settings: Settings, monkeypatch
) -> None:
    payload = json.dumps({"faithful": False, "issues": []})
    monkeypatch.setattr("agentic_rag.graph.complete", MagicMock(return_value=payload))

    verify = _make_verify_node(settings)
    result = verify({"question": "q", "draft": "answer", "chunks": [], "retries": 0})

    assert result["verdict"] == "unfaithful"


def test_verify_decision_finalizes_on_pass() -> None:
    assert _verify_decision({"verdict": "pass", "retries": 0}) == "finalize"


def test_verify_decision_regenerates_on_first_failure() -> None:
    assert _verify_decision({"verdict": "unfaithful", "retries": 1}) == "generate"


def test_verify_decision_finalizes_after_retry_budget_exhausted() -> None:
    # retries=2 means verify has already failed twice (initial + 1 retry);
    # the graph must stop looping and finalize with the honest fallback.
    assert _verify_decision({"verdict": "unfaithful", "retries": 2}) == "finalize"
