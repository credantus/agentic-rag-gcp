"""Minimal observability: JSON logging to stdout and a node-timing decorator."""

from __future__ import annotations

import functools
import json
import logging
import sys
import time
from collections.abc import Callable
from typing import Any, TypeVar

F = TypeVar("F", bound=Callable[..., dict[str, Any]])


class _JsonFormatter(logging.Formatter):
    """Formats log records as single-line JSON objects."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        # Include any structured fields passed via `extra=...`.
        reserved = logging.LogRecord("", 0, "", 0, "", (), None).__dict__.keys()
        for key, value in record.__dict__.items():
            if key not in reserved and key not in payload:
                payload[key] = value
        return json.dumps(payload, default=str)


def configure_logging(level: int = logging.INFO) -> None:
    """Configure stdlib logging to emit JSON lines to stdout (idempotent)."""
    root = logging.getLogger()
    if getattr(root, "_agentic_rag_configured", False):
        return

    handler = logging.StreamHandler(stream=sys.stdout)
    handler.setFormatter(_JsonFormatter())
    root.handlers = [handler]
    root.setLevel(level)
    root._agentic_rag_configured = True  # type: ignore[attr-defined]


def timed(node: str) -> Callable[[F], F]:
    """Decorator for LangGraph node functions.

    Measures the wrapped node's execution time and appends
    ``"{node}:{ms}ms"`` to the returned state's ``trace`` list, merging it
    with any ``trace`` already present in the input state.
    """

    def decorator(func: F) -> F:
        @functools.wraps(func)
        def wrapper(state: dict[str, Any], *args: Any, **kwargs: Any) -> dict[str, Any]:
            start = time.perf_counter()
            result = func(state, *args, **kwargs)
            elapsed_ms = int((time.perf_counter() - start) * 1000)

            trace = list(state.get("trace", []))
            trace.append(f"{node}:{elapsed_ms}ms")
            result = dict(result)
            result["trace"] = trace
            return result

        return wrapper  # type: ignore[return-value]

    return decorator
