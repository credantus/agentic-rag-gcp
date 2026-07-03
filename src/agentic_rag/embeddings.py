"""Text embedding via the Gemini API (google-genai SDK)."""

from __future__ import annotations

import logging
import time

from google import genai
from google.genai import types

from agentic_rag.config import Settings

logger = logging.getLogger(__name__)

_BATCH_SIZE = 100
_MAX_ATTEMPTS = 3
_BACKOFF_SECONDS = 1.0


def embed_texts(
    texts: list[str],
    settings: Settings,
    task_type: str = "RETRIEVAL_DOCUMENT",
) -> list[list[float]]:
    """Embed a list of texts, batching requests of up to 100 and retrying
    transient failures with a simple linear backoff (3 attempts per batch).

    ``task_type`` controls Gemini's asymmetric embedding mode: text-embedding-004
    optimizes documents ("RETRIEVAL_DOCUMENT", the default, used at ingest time)
    and search queries ("RETRIEVAL_QUERY", used when embedding the user's
    question in the retrieve node) differently. Passing the wrong task_type for
    a query degrades retrieval recall against the correct chunks.
    """
    if not texts:
        return []

    client = genai.Client(api_key=settings.gemini_api_key)
    embeddings: list[list[float]] = []

    for start in range(0, len(texts), _BATCH_SIZE):
        batch = texts[start : start + _BATCH_SIZE]
        embeddings.extend(_embed_batch(client, batch, settings, task_type))

    return embeddings


def _embed_batch(
    client: genai.Client,
    batch: list[str],
    settings: Settings,
    task_type: str = "RETRIEVAL_DOCUMENT",
) -> list[list[float]]:
    last_error: Exception | None = None
    for attempt in range(1, _MAX_ATTEMPTS + 1):
        try:
            result = client.models.embed_content(
                model=settings.embed_model,
                contents=batch,
                config=types.EmbedContentConfig(task_type=task_type),
            )
            return [embedding.values for embedding in result.embeddings]
        except Exception as exc:  # noqa: BLE001 - retry any transient SDK/network error
            last_error = exc
            logger.warning(
                "embed_content batch failed",
                extra={"attempt": attempt, "batch_size": len(batch), "error": str(exc)},
            )
            if attempt < _MAX_ATTEMPTS:
                time.sleep(_BACKOFF_SECONDS * attempt)

    raise RuntimeError(f"embed_content failed after {_MAX_ATTEMPTS} attempts") from last_error
