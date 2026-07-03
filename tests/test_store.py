"""Tests for FaissStore add/search/save/load, using synthetic embeddings (no network)."""

from __future__ import annotations

import pytest

from agentic_rag.config import Settings
from agentic_rag.store import Chunk, FaissStore, VertexVectorStore, get_store


def _chunk(i: int, source: str = "doc") -> Chunk:
    return Chunk(id=f"{source}#{i}", text=f"synthetic chunk {i}", source=source)


def test_add_and_search_returns_most_similar_chunk(settings: Settings) -> None:
    store = FaissStore(settings)
    chunks = [_chunk(0), _chunk(1), _chunk(2)]
    embeddings = [[1.0, 0.0], [0.0, 1.0], [-1.0, 0.0]]
    store.add(chunks, embeddings)

    results = store.search([1.0, 0.0], k=1)

    assert len(results) == 1
    assert results[0].id == "doc#0"
    assert results[0].score == pytest.approx(1.0, abs=1e-5)


def test_search_respects_k(settings: Settings) -> None:
    store = FaissStore(settings)
    chunks = [_chunk(i) for i in range(5)]
    embeddings = [[float(i), 1.0] for i in range(5)]
    store.add(chunks, embeddings)

    results = store.search([2.0, 1.0], k=3)

    assert len(results) == 3


def test_search_caps_k_to_available_chunks(settings: Settings) -> None:
    store = FaissStore(settings)
    store.add([_chunk(0)], [[1.0, 0.0]])

    results = store.search([1.0, 0.0], k=10)

    assert len(results) == 1


def test_search_on_empty_store_returns_empty_list(settings: Settings) -> None:
    store = FaissStore(settings)
    assert store.search([1.0, 0.0], k=5) == []


def test_add_with_mismatched_lengths_raises(settings: Settings) -> None:
    store = FaissStore(settings)
    with pytest.raises(ValueError):
        store.add([_chunk(0), _chunk(1)], [[1.0, 0.0]])


def test_add_with_empty_chunks_is_a_noop(settings: Settings) -> None:
    store = FaissStore(settings)
    store.add([], [])
    assert store.search([1.0, 0.0], k=5) == []


def test_save_without_add_raises(settings: Settings) -> None:
    store = FaissStore(settings)
    with pytest.raises(RuntimeError):
        store.save()


def test_save_then_load_roundtrip_preserves_chunks_and_search(settings: Settings) -> None:
    store = FaissStore(settings)
    chunks = [_chunk(0), _chunk(1), _chunk(2)]
    embeddings = [[1.0, 0.0], [0.0, 1.0], [-1.0, 0.0]]
    store.add(chunks, embeddings)
    store.save()

    assert (settings.index_dir / FaissStore.INDEX_FILENAME).exists()
    assert (settings.index_dir / FaissStore.CHUNKS_FILENAME).exists()

    loaded_store = FaissStore(settings)
    loaded_store.load()
    results = loaded_store.search([1.0, 0.0], k=1)

    assert len(results) == 1
    assert results[0].id == "doc#0"
    assert results[0].text == "synthetic chunk 0"


def test_load_without_persisted_data_raises(settings: Settings) -> None:
    store = FaissStore(settings)
    with pytest.raises(FileNotFoundError):
        store.load()


def test_get_store_returns_faiss_store_by_default(settings: Settings) -> None:
    store = get_store(settings)
    assert isinstance(store, FaissStore)


def test_get_store_returns_vertex_store_when_configured(settings: Settings) -> None:
    vertex_settings = settings.model_copy(update={"store_backend": "vertex"})
    store = get_store(vertex_settings)
    assert isinstance(store, VertexVectorStore)


def test_get_store_raises_on_unknown_backend(settings: Settings) -> None:
    with pytest.raises(ValueError):
        # store_backend is a Literal at the type level; force an invalid
        # value the way a bad env var would produce it at runtime.
        bad_settings = settings.model_copy(update={"store_backend": "pinecone"})
        get_store(bad_settings)


def test_vertex_store_methods_raise_not_implemented(settings: Settings) -> None:
    store = VertexVectorStore(settings)
    with pytest.raises(NotImplementedError):
        store.add([_chunk(0)], [[1.0, 0.0]])
    with pytest.raises(NotImplementedError):
        store.search([1.0, 0.0], k=1)
    with pytest.raises(NotImplementedError):
        store.save()
    with pytest.raises(NotImplementedError):
        store.load()
