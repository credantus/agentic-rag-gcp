"""Corpus ingestion: markdown chunking, embedding, and indexing.

Run as a script to (re)build the local index from ``settings.corpus_dir``::

    python -m agentic_rag.ingest
"""

from __future__ import annotations

import logging
import re
import sys

from agentic_rag.config import Settings, get_settings
from agentic_rag.embeddings import embed_texts
from agentic_rag.observability import configure_logging
from agentic_rag.store import Chunk, get_store

logger = logging.getLogger(__name__)

_HEADER_PATTERN = re.compile(r"(?=^## )", flags=re.MULTILINE)


def chunk_markdown(
    text: str,
    source: str,
    max_chars: int = 1600,
    overlap: int = 240,
) -> list[Chunk]:
    """Split a markdown document into overlapping chunks.

    Strategy: first split on ``##`` headers (each section stays together as
    a semantic unit), then apply a sliding window with ``overlap`` to any
    section still longer than ``max_chars``. Chunk ids are
    ``f"{source}#{i}"``, numbered in document order.
    """
    text = text.strip()
    if not text:
        return []

    sections = [section.strip() for section in _HEADER_PATTERN.split(text) if section.strip()]
    if not sections:
        sections = [text]

    windows: list[str] = []
    for section in sections:
        windows.extend(_sliding_window(section, max_chars, overlap))

    return [
        Chunk(id=f"{source}#{i}", text=window, source=source)
        for i, window in enumerate(windows)
    ]


def _sliding_window(text: str, max_chars: int, overlap: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]

    if overlap >= max_chars:
        raise ValueError(f"overlap ({overlap}) must be smaller than max_chars ({max_chars})")

    step = max_chars - overlap
    windows: list[str] = []
    start = 0
    while start < len(text):
        end = start + max_chars
        windows.append(text[start:end])
        if end >= len(text):
            break
        start += step
    return windows


def ingest_corpus(settings: Settings) -> int:
    """Chunk, embed, and index every ``*.md`` file in ``settings.corpus_dir``.

    Returns the total number of chunks ingested.
    """
    corpus_dir = settings.corpus_dir
    md_files = sorted(corpus_dir.glob("*.md"))
    if not md_files:
        logger.warning("no markdown files found", extra={"corpus_dir": str(corpus_dir)})
        return 0

    all_chunks: list[Chunk] = []
    for path in md_files:
        text = path.read_text(encoding="utf-8")
        all_chunks.extend(chunk_markdown(text, source=path.stem))

    if not all_chunks:
        return 0

    embeddings = embed_texts([chunk.text for chunk in all_chunks], settings)

    store = get_store(settings)
    store.add(all_chunks, embeddings)
    store.save()

    logger.info(
        "ingestion complete",
        extra={"n_files": len(md_files), "n_chunks": len(all_chunks)},
    )
    return len(all_chunks)


def main() -> None:
    configure_logging()
    settings = get_settings()
    n_chunks = ingest_corpus(settings)
    if n_chunks == 0:
        print(f"No chunks ingested. Check corpus_dir: {settings.corpus_dir}", file=sys.stderr)
        sys.exit(1)
    print(f"Ingested {n_chunks} chunks into {settings.index_dir}")


if __name__ == "__main__":
    main()
