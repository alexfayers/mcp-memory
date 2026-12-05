"""Opt-in local embeddings for semantic search, built with the ``semantic`` extra.

Each entity's name and live observations are embedded into one unit vector stored as a float32
BLOB. Dense search scores every stored vector of a project by dot product and returns the top hits.
Blended search fuses the lexical and dense rankings with reciprocal rank fusion.
"""

from __future__ import annotations

from collections.abc import Callable
import hashlib
from typing import TYPE_CHECKING

import numpy as np

from .storage import open_writable

if TYPE_CHECKING:
    from datetime import datetime
    from pathlib import Path

    from .storage import Storage

DEFAULT_MODEL = "BAAI/bge-small-en-v1.5"
_BATCH = 64
_POOL = 100
_RRF_OFFSET = 60

Embedder = Callable[[list[str]], list[list[float]]]


def fastembed_embedder(model: str = DEFAULT_MODEL) -> Embedder:
    """Return an embedder running ``model`` locally through ONNX, downloading it on first use."""
    try:
        from fastembed import TextEmbedding  # ruff: ignore[import-outside-top-level] - optional extra
    except ImportError as error:
        raise SystemExit("semantic search needs the extra: uv tool install 'mcp-memory[semantic]'") from error
    engine = TextEmbedding(model_name=model)
    return lambda texts: [vector.tolist() for vector in engine.embed(texts)]


def _unit_blobs(embedder: Embedder, texts: list[str]) -> list[bytes]:
    vectors = np.asarray(embedder(texts), dtype=np.float32)
    return [row.tobytes() for row in vectors / np.linalg.norm(vectors, axis=1, keepdims=True)]


def _text_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def embed_entities(db: Storage, embedder: Embedder, model: str) -> int:
    """Embed every live entity whose text has no current vector for ``model`` and return how many were embedded."""
    rows = db.connection.query_all(
        "SELECT e.id, e.name || ' ' || COALESCE((SELECT GROUP_CONCAT(content, ' ') FROM ("
        "SELECT content FROM observations o WHERE o.entity_id = e.id AND o.deleted_at IS NULL ORDER BY o.id"
        ")), '') AS text, v.content_hash FROM entities e "
        "LEFT JOIN entity_embeddings v ON v.entity_id = e.id AND v.model = ? WHERE e.deleted_at IS NULL",
        (model,),
    )
    hashed = [(row["id"], row["text"], _text_hash(row["text"]), row["content_hash"]) for row in rows]
    stale = [(entity_id, text, digest) for entity_id, text, digest, stored in hashed if digest != stored]
    for start in range(0, len(stale), _BATCH):
        batch = stale[start : start + _BATCH]
        blobs = _unit_blobs(embedder, [text for _, text, _ in batch])
        with db.connection.transaction():
            db.connection.write_many(
                "INSERT OR REPLACE INTO entity_embeddings (entity_id, model, vector, content_hash) VALUES (?, ?, ?, ?)",
                [(entity_id, model, blob, digest) for (entity_id, _, digest), blob in zip(batch, blobs, strict=True)],
            )
    return len(stale)


def dense_search(
    db: Storage, embedder: Embedder, model: str, project: str, query: str, *, limit: int
) -> list[tuple[str, float]]:
    """Return the ``limit`` entity names of ``project`` closest to ``query`` with their cosine similarity."""
    rows = db.connection.query_all(
        "SELECT e.name, v.vector FROM entity_embeddings v JOIN entities e ON e.id = v.entity_id "
        "JOIN projects p ON p.id = e.project_id WHERE v.model = ? AND p.name = ? AND e.deleted_at IS NULL",
        (model, project),
    )
    if not rows:
        return []
    matrix = np.stack([np.frombuffer(row["vector"], dtype=np.float32) for row in rows])
    scores = matrix @ np.frombuffer(_unit_blobs(embedder, [query])[0], dtype=np.float32)
    best = np.argsort(-scores)[:limit]
    return [(rows[i]["name"], float(scores[i])) for i in best]


def fuse(*rankings: list[str]) -> list[str]:
    """Return the names of all ``rankings`` best first by reciprocal rank fusion, ties in first-seen order."""
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, name in enumerate(ranking):
            scores[name] = scores.get(name, 0.0) + 1 / (_RRF_OFFSET + rank)
    return sorted(scores, key=lambda name: -scores[name])


def fused_names(
    db: Storage,
    embedder: Embedder,
    model: str,
    project: str,
    query: str,
    *,
    limit: int,
    now: datetime | None = None,
) -> list[str]:
    """Return up to ``limit`` entity names of ``project`` ranked by fusing lexical search with dense search."""
    pool = max(limit, _POOL)
    lexical = db.reads.search(project, query, limit=pool, now=now, include_relations=False)["entities"]
    dense = dense_search(db, embedder, model, project, query, limit=pool)
    return fuse([entity.name for entity in lexical], [name for name, _ in dense])[:limit]


def embed_database(path: Path, model: str) -> int:
    """Embed the new and changed entities of the database at ``path`` with ``model`` and return how many."""
    db = open_writable(path)
    try:
        return embed_entities(db, fastembed_embedder(model), model)
    finally:
        db.connection.close()
