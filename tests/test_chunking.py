"""Tests for agentic_rag.ingest.chunk_markdown edge cases."""

from __future__ import annotations

import pytest

from agentic_rag.ingest import _sliding_window, chunk_markdown
from agentic_rag.store import Chunk


def test_empty_document_returns_no_chunks() -> None:
    assert chunk_markdown("", source="empty") == []
    assert chunk_markdown("   \n\n  ", source="whitespace-only") == []


def test_short_document_returns_a_single_chunk() -> None:
    text = "Just a short paragraph with no headers, well under max_chars."
    chunks = chunk_markdown(text, source="short-doc")

    assert len(chunks) == 1
    assert chunks[0].text == text
    assert chunks[0].source == "short-doc"
    assert chunks[0].id == "short-doc#0"


def test_chunks_are_valid_chunk_instances() -> None:
    chunks = chunk_markdown("Some content here.", source="doc")
    assert all(isinstance(c, Chunk) for c in chunks)


def test_splits_on_h2_headers_first() -> None:
    text = (
        "Intro paragraph before any header.\n\n"
        "## Section One\n"
        "Content of section one.\n\n"
        "## Section Two\n"
        "Content of section two."
    )
    chunks = chunk_markdown(text, source="doc", max_chars=1600, overlap=240)

    # The intro (no header) plus each "## " section becomes its own chunk,
    # since none of them individually exceed max_chars.
    assert len(chunks) == 3
    assert chunks[0].text.startswith("Intro paragraph")
    assert chunks[1].text.startswith("## Section One")
    assert chunks[2].text.startswith("## Section Two")


def test_chunk_ids_are_sequential_per_source() -> None:
    text = "## A\nfirst\n\n## B\nsecond\n\n## C\nthird"
    chunks = chunk_markdown(text, source="mysource")

    assert [c.id for c in chunks] == ["mysource#0", "mysource#1", "mysource#2"]
    assert all(c.source == "mysource" for c in chunks)


def test_long_section_is_split_with_sliding_window() -> None:
    # No headers at all: one long section that must be windowed.
    text = "x" * 5000
    chunks = chunk_markdown(text, source="long-doc", max_chars=1600, overlap=240)

    assert len(chunks) > 1
    for chunk in chunks[:-1]:
        assert len(chunk.text) == 1600
    # Every window (except possibly the tail) should be followed by a
    # window that starts `max_chars - overlap` characters later, so
    # consecutive windows share an `overlap`-sized suffix/prefix.
    step = 1600 - 240
    assert chunks[1].text[:240] == chunks[0].text[step : step + 240]


def test_sliding_window_covers_full_text_without_gaps() -> None:
    text = "abcdefghijklmnopqrstuvwxyz" * 100  # 2600 chars
    windows = _sliding_window(text, max_chars=1000, overlap=100)

    # Reconstruct coverage: every character index must appear in at least
    # one window.
    covered = bytearray(len(text))
    step = 1000 - 100
    for i, window in enumerate(windows):
        start = i * step
        for offset in range(len(window)):
            covered[start + offset] = 1
    assert all(covered), "sliding window left a gap uncovered"


def test_last_window_is_not_padded_short() -> None:
    text = "y" * 1650  # max_chars=1600, overlap=240 -> two windows expected
    windows = _sliding_window(text, max_chars=1600, overlap=240)

    assert len(windows) == 2
    assert len(windows[0]) == 1600
    # Tail window is whatever remains, not padded.
    assert windows[1] == text[1600 - 240 :]


def test_overlap_equal_or_larger_than_max_chars_raises() -> None:
    with pytest.raises(ValueError):
        _sliding_window("z" * 5000, max_chars=500, overlap=500)


def test_ids_restart_per_document_but_stay_globally_unique_via_source() -> None:
    doc_a = chunk_markdown("## H\ncontent a", source="doc-a")
    doc_b = chunk_markdown("## H\ncontent b", source="doc-b")

    assert doc_a[0].id == "doc-a#0"
    assert doc_b[0].id == "doc-b#0"
    assert doc_a[0].id != doc_b[0].id
