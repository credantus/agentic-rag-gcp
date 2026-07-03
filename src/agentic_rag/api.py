"""FastAPI application exposing the agentic RAG pipeline.

Run locally with::

    python -m agentic_rag.api

which starts uvicorn on ``0.0.0.0:8080``.
"""

from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel

from agentic_rag.config import get_settings
from agentic_rag.graph import QueryResult, run_query
from agentic_rag.observability import configure_logging

configure_logging()

app = FastAPI(
    title="agentic-rag-gcp",
    description="Production-style agentic RAG reference implementation on GCP.",
    version="0.1.0",
)


class QueryRequest(BaseModel):
    question: str


class HealthResponse(BaseModel):
    status: str


@app.post("/query", response_model=QueryResult)
def query(request: QueryRequest) -> QueryResult:
    """Run a question through the agentic RAG graph and return the answer."""
    settings = get_settings()
    return run_query(request.question, settings)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Liveness/readiness probe."""
    return HealthResponse(status="ok")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("agentic_rag.api:app", host="0.0.0.0", port=8080)
