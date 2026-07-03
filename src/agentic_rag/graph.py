"""LangGraph definition for the agentic RAG pipeline.

Graph shape (see README for the mermaid diagram)::

    question -> [route] --direct--> [generate_direct] --------------------+
                   |rag                                                   v
                   +-> [retrieve] -> [grade_chunks] -> [generate] -> [verify] -> [finalize]
                                                             ^  fail (1 retry)  |
                                                             +-------------------+

- ``route``: classifies the question as needing retrieval ("rag") or not ("direct").
- ``grade_chunks``: LLM-as-judge filters out irrelevant retrieved chunks (CRAG).
- ``generate``: answers strictly from the (filtered) context, citing ``[source]``.
- ``verify``: self-checks faithfulness; on failure, regenerates once with
  feedback appended to the prompt; if it fails again, ``finalize`` emits an
  honest "insufficient context" answer instead of the unfaithful draft.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel

from agentic_rag.config import Settings, get_settings
from agentic_rag.embeddings import embed_texts
from agentic_rag.llm import complete
from agentic_rag.observability import timed
from agentic_rag.prompts import (
    GENERATOR_PROMPT,
    GRADER_PROMPT,
    ROUTER_PROMPT,
    VERIFIER_PROMPT,
)
from agentic_rag.store import Chunk, get_store

logger = logging.getLogger(__name__)

INSUFFICIENT_CONTEXT_ANSWER = (
    "I don't have enough reliable information in the knowledge base to "
    "answer this question confidently."
)


class AgentState(TypedDict, total=False):
    """Mutable state threaded through the LangGraph nodes."""

    question: str
    route: str
    chunks: list[Chunk]
    draft: str
    verdict: str
    retries: int
    answer: str
    citations: list[str]
    trace: list[str]


class QueryResult(BaseModel):
    """Public result returned by ``run_query`` and the ``/query`` API."""

    answer: str
    citations: list[str]
    route: str
    latency_ms: int
    trace: list[str]
    retrieved_contexts: list[str] = []
    """Text of the graded (post-CRAG-filter) chunks actually used to ground the
    answer, in retrieval order. Empty on the "direct" route. Used by
    ``evals/run_ragas.py`` to score faithfulness/context_precision against the
    real retrieved text instead of citation tags.
    """


def _extract_citations(text: str) -> list[str]:
    """Pull unique ``[source]`` tags out of generated text, in order of appearance."""
    citations: list[str] = []
    start = 0
    while True:
        open_idx = text.find("[", start)
        if open_idx == -1:
            break
        close_idx = text.find("]", open_idx)
        if close_idx == -1:
            break
        tag = text[open_idx + 1 : close_idx].strip()
        if tag and tag not in citations:
            citations.append(tag)
        start = close_idx + 1
    return citations


def _make_route_node(settings: Settings):
    @timed("route")
    def route(state: AgentState) -> AgentState:
        response = complete(
            ROUTER_PROMPT.format(question=state["question"]),
            settings,
        )
        decision = "direct" if "direct" in response.strip().lower() else "rag"
        return {"route": decision}

    return route


def _make_retrieve_node(settings: Settings):
    @timed("retrieve")
    def retrieve(state: AgentState) -> AgentState:
        store = get_store(settings)
        store.load()
        [query_embedding] = embed_texts(
            [state["question"]], settings, task_type="RETRIEVAL_QUERY"
        )
        chunks = store.search(query_embedding, settings.top_k)
        return {"chunks": chunks}

    return retrieve


def _make_grade_chunks_node(settings: Settings):
    @timed("grade_chunks")
    def grade_chunks(state: AgentState) -> AgentState:
        relevant: list[Chunk] = []
        for chunk in state.get("chunks", []):
            verdict = complete(
                GRADER_PROMPT.format(
                    question=state["question"],
                    source=chunk.source,
                    chunk_text=chunk.text,
                ),
                settings,
            )
            if "yes" in verdict.strip().lower():
                relevant.append(chunk)
        return {"chunks": relevant}

    return grade_chunks


def _build_context(chunks: list[Chunk]) -> str:
    return "\n\n".join(f"[{chunk.source}]\n{chunk.text}" for chunk in chunks)


def _make_generate_node(settings: Settings):
    @timed("generate")
    def generate(state: AgentState) -> AgentState:
        context = _build_context(state.get("chunks", []))
        prompt = GENERATOR_PROMPT.format(context=context, question=state["question"])
        feedback = state.get("verdict")
        if feedback and feedback != "pass":
            prompt += (
                "\n\nYour previous answer failed a faithfulness check for the "
                f"following reason(s): {feedback}\n"
                "Regenerate the answer, fixing these issues and citing only "
                "information actually present in the context above."
            )
        draft = complete(prompt, settings)
        return {"draft": draft}

    return generate


def _make_verify_node(settings: Settings):
    @timed("verify")
    def verify(state: AgentState) -> AgentState:
        context = _build_context(state.get("chunks", []))
        raw = complete(
            VERIFIER_PROMPT.format(context=context, draft=state.get("draft", "")),
            settings,
            json_mode=True,
        )
        try:
            parsed = json.loads(raw)
            faithful = bool(parsed.get("faithful", False))
            issues = parsed.get("issues", [])
        except (json.JSONDecodeError, AttributeError):
            faithful = False
            issues = ["verifier returned malformed JSON"]

        retries = state.get("retries", 0)
        if faithful:
            return {"verdict": "pass", "retries": retries}
        return {"verdict": "; ".join(issues) or "unfaithful", "retries": retries + 1}

    return verify


def _make_generate_direct_node(settings: Settings):
    @timed("generate_direct")
    def generate_direct(state: AgentState) -> AgentState:
        answer = complete(
            state["question"],
            settings,
            system=(
                "You are a helpful, concise assistant. Answer directly; "
                "no document lookup is needed for this question."
            ),
        )
        return {"draft": answer, "verdict": "pass"}

    return generate_direct


@timed("finalize")
def finalize(state: AgentState) -> AgentState:
    if state.get("verdict") == "pass":
        answer = state.get("draft", "")
    else:
        answer = INSUFFICIENT_CONTEXT_ANSWER
    return {"answer": answer, "citations": _extract_citations(answer)}


def _route_decision(state: AgentState) -> Literal["retrieve", "generate_direct"]:
    return "generate_direct" if state.get("route") == "direct" else "retrieve"


def _verify_decision(state: AgentState) -> Literal["generate", "finalize"]:
    if state.get("verdict") == "pass":
        return "finalize"
    # "retries" counts failed verify attempts; allow exactly one regeneration.
    if state.get("retries", 0) >= 2:
        return "finalize"
    return "generate"


def build_graph(settings: Settings):
    """Build and compile the LangGraph state machine described in the module docstring."""

    workflow = StateGraph(AgentState)

    workflow.add_node("route", _make_route_node(settings))
    workflow.add_node("retrieve", _make_retrieve_node(settings))
    workflow.add_node("grade_chunks", _make_grade_chunks_node(settings))
    workflow.add_node("generate", _make_generate_node(settings))
    workflow.add_node("verify", _make_verify_node(settings))
    workflow.add_node("generate_direct", _make_generate_direct_node(settings))
    workflow.add_node("finalize", finalize)

    workflow.add_edge(START, "route")
    workflow.add_conditional_edges(
        "route",
        _route_decision,
        {"retrieve": "retrieve", "generate_direct": "generate_direct"},
    )
    workflow.add_edge("retrieve", "grade_chunks")
    workflow.add_edge("grade_chunks", "generate")
    workflow.add_edge("generate", "verify")
    workflow.add_conditional_edges(
        "verify",
        _verify_decision,
        {"generate": "generate", "finalize": "finalize"},
    )
    workflow.add_edge("generate_direct", "finalize")
    workflow.add_edge("finalize", END)

    return workflow.compile()


def run_query(question: str, settings: Settings | None = None) -> QueryResult:
    """Run a single question through the compiled graph and return the result."""
    settings = settings or get_settings()
    graph = build_graph(settings)

    start = time.perf_counter()
    initial_state: AgentState = {"question": question, "retries": 0, "trace": []}
    final_state = graph.invoke(initial_state)
    latency_ms = int((time.perf_counter() - start) * 1000)

    logger.info(
        "query completed",
        extra={"route": final_state.get("route"), "latency_ms": latency_ms},
    )

    return QueryResult(
        answer=final_state.get("answer", ""),
        citations=final_state.get("citations", []),
        route=final_state.get("route", "direct"),
        latency_ms=latency_ms,
        trace=final_state.get("trace", []),
        retrieved_contexts=[chunk.text for chunk in final_state.get("chunks", [])],
    )
