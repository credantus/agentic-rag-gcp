"""Vector store abstraction: a local FAISS implementation plus a documented
Vertex AI Vector Search adapter skeleton for production.
"""

from __future__ import annotations

import json
import logging
from typing import Protocol, runtime_checkable

import numpy as np
from pydantic import BaseModel

from agentic_rag.config import Settings

logger = logging.getLogger(__name__)


class Chunk(BaseModel):
    """A unit of retrievable text with its source document and optional score."""

    id: str
    text: str
    source: str
    score: float | None = None


@runtime_checkable
class VectorStore(Protocol):
    """Storage + similarity search over embedded chunks."""

    def add(self, chunks: list[Chunk], embeddings: list[list[float]]) -> None:
        """Add chunks and their pre-computed embeddings to the store."""
        ...

    def search(self, embedding: list[float], k: int) -> list[Chunk]:
        """Return the top-``k`` chunks most similar to ``embedding``."""
        ...

    def save(self) -> None:
        """Persist the store to disk."""
        ...

    def load(self) -> None:
        """Load a previously persisted store from disk."""
        ...


class FaissStore:
    """Local, file-backed vector store using FAISS ``IndexFlatIP`` (cosine
    similarity via L2-normalized vectors).

    Persists two files under ``settings.index_dir``:
    - ``index.faiss``: the raw FAISS index.
    - ``chunks.json``: the ``Chunk`` metadata, in the same order as the
      vectors were added, so index position doubles as chunk lookup key.
    """

    INDEX_FILENAME = "index.faiss"
    CHUNKS_FILENAME = "chunks.json"

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._index_dir = settings.index_dir
        self._index = None  # lazily created on first add(), or via load()
        self._chunks: list[Chunk] = []

    def add(self, chunks: list[Chunk], embeddings: list[list[float]]) -> None:
        if len(chunks) != len(embeddings):
            raise ValueError(
                f"chunks ({len(chunks)}) and embeddings ({len(embeddings)}) length mismatch"
            )
        if not chunks:
            return

        import faiss

        vectors = np.array(embeddings, dtype="float32")
        faiss.normalize_L2(vectors)

        if self._index is None:
            self._index = faiss.IndexFlatIP(vectors.shape[1])

        self._index.add(vectors)
        self._chunks.extend(chunks)

    def search(self, embedding: list[float], k: int) -> list[Chunk]:
        if self._index is None or self._index.ntotal == 0:
            return []

        import faiss

        query = np.array([embedding], dtype="float32")
        faiss.normalize_L2(query)

        k = min(k, self._index.ntotal)
        scores, indices = self._index.search(query, k)

        results: list[Chunk] = []
        for score, idx in zip(scores[0], indices[0], strict=True):
            if idx == -1:
                continue
            chunk = self._chunks[idx]
            results.append(chunk.model_copy(update={"score": float(score)}))
        return results

    def save(self) -> None:
        if self._index is None:
            raise RuntimeError("cannot save an empty store: call add() first")

        import faiss

        self._index_dir.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self._index, str(self._index_dir / self.INDEX_FILENAME))

        chunks_path = self._index_dir / self.CHUNKS_FILENAME
        chunks_path.write_text(
            json.dumps([chunk.model_dump() for chunk in self._chunks], indent=2),
            encoding="utf-8",
        )
        logger.info(
            "faiss store saved",
            extra={"n_chunks": len(self._chunks), "index_dir": str(self._index_dir)},
        )

    def load(self) -> None:
        import faiss

        index_path = self._index_dir / self.INDEX_FILENAME
        chunks_path = self._index_dir / self.CHUNKS_FILENAME
        if not index_path.exists() or not chunks_path.exists():
            raise FileNotFoundError(
                f"no persisted store found in {self._index_dir}; run ingestion first"
            )

        self._index = faiss.read_index(str(index_path))
        raw_chunks = json.loads(chunks_path.read_text(encoding="utf-8"))
        self._chunks = [Chunk.model_validate(item) for item in raw_chunks]


class VertexVectorStore:
    """Skeleton adapter for Vertex AI Vector Search (production backend).

    This class documents the shape of a production-grade migration from the
    local FAISS store without implementing it, since it requires a live GCP
    project, a deployed index endpoint, and billable resources that don't
    belong in a portfolio/demo repo.

    Mapping from ``FaissStore`` concepts to Vertex AI Vector Search:
    - ``add()``      -> ``MatchingEngineIndex.upsert_datapoints()``, with
                        ``Chunk.id`` as the datapoint id and the chunk fields
                        (source, text) stored as `restricts`/metadata in a
                        companion datastore (e.g. Firestore) keyed by id,
                        since Vector Search itself only stores ids + vectors.
    - ``search()``   -> ``MatchingEngineIndexEndpoint.find_neighbors()``,
                        then hydrate the returned neighbor ids back into
                        ``Chunk`` objects from the companion datastore.
    - ``save()``     -> triggering an index update (streaming or batch
                        re-build) via the Vertex AI SDK; Vector Search
                        indexes are managed server-side, not written to a
                        local file.
    - ``load()``     -> resolving the deployed
                        ``MatchingEngineIndexEndpoint`` by id/name; there is
                        no local state to load, the endpoint is already live.

    See README.md, section "Production path", for the full migration plan.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def add(self, chunks: list[Chunk], embeddings: list[list[float]]) -> None:
        raise NotImplementedError("See README §Production")

    def search(self, embedding: list[float], k: int) -> list[Chunk]:
        raise NotImplementedError("See README §Production")

    def save(self) -> None:
        raise NotImplementedError("See README §Production")

    def load(self) -> None:
        raise NotImplementedError("See README §Production")


def get_store(settings: Settings) -> VectorStore:
    """Instantiate the configured ``VectorStore`` backend."""
    if settings.store_backend == "faiss":
        return FaissStore(settings)
    if settings.store_backend == "vertex":
        return VertexVectorStore(settings)
    raise ValueError(f"unknown store_backend: {settings.store_backend!r}")
