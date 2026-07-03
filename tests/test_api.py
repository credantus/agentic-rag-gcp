"""Tests for the FastAPI app, with `run_query` mocked (no LLM/network calls)."""

from __future__ import annotations

from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from agentic_rag.api import app
from agentic_rag.graph import QueryResult


def test_health_endpoint() -> None:
    client = TestClient(app)
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_query_endpoint_returns_query_result(monkeypatch) -> None:
    fake_result = QueryResult(
        answer="Tokenization at the edge keeps card data out of scope [pci-serverless].",
        citations=["pci-serverless"],
        route="rag",
        latency_ms=42,
        trace=["route:1ms", "retrieve:2ms"],
    )
    mock_run_query = MagicMock(return_value=fake_result)
    monkeypatch.setattr("agentic_rag.api.run_query", mock_run_query)

    client = TestClient(app)
    response = client.post("/query", json={"question": "How does PCI scope reduction work?"})

    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == fake_result.answer
    assert body["citations"] == ["pci-serverless"]
    assert body["route"] == "rag"
    assert body["latency_ms"] == 42
    mock_run_query.assert_called_once()


def test_query_endpoint_passes_question_through_to_run_query(monkeypatch) -> None:
    fake_result = QueryResult(answer="hi", citations=[], route="direct", latency_ms=1, trace=[])
    mock_run_query = MagicMock(return_value=fake_result)
    monkeypatch.setattr("agentic_rag.api.run_query", mock_run_query)

    client = TestClient(app)
    client.post("/query", json={"question": "hello there"})

    args, _ = mock_run_query.call_args
    assert args[0] == "hello there"


def test_query_endpoint_requires_question_field() -> None:
    client = TestClient(app)
    response = client.post("/query", json={})

    assert response.status_code == 422
