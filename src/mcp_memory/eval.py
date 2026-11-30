"""Ranking-quality metrics over recorded retrieval telemetry.

Pure, dependency-free scoring functions plus helpers that turn the ``surfaced_entities``
table (populated by the implicit-usefulness observer) into labelled queries: the relevance
label for a surfaced entity is simply "it was used afterwards" (``used_at IS NOT NULL``).
This makes search accuracy a measured number - mean precision@k and MRR over real queries -
rather than a guess, and gives phase D a regression gate it must not degrade.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
import functools
import math
from pathlib import Path
import sqlite3
import time
from typing import TYPE_CHECKING

from .config import get_eval_cache_ttl_seconds
from .storage import open_readonly
from .storage.pure.sql import parse_date

if TYPE_CHECKING:
    from .storage import Storage

__all__ = ["time"]

# Tool name for a cross-project search, whose labelled query re-runs against all projects.
_ALL_PROJECTS_TOOL = "search_all_projects"

_cache: dict[tuple[int, str | None, int], tuple[EvalReport, float]] = {}


def precision_at_k(ranked: Sequence[str], relevant: set[str], k: int) -> float:
    """Fraction of the top-k ranked items that are relevant.

    The denominator is ``min(k, len(ranked))`` so a short result list is not penalised for
    having fewer than k slots. Returns 0.0 when there are no items to score.
    """
    cutoff = min(k, len(ranked))
    if cutoff <= 0:
        return 0.0
    hits = sum(1 for name in ranked[:cutoff] if name in relevant)
    return hits / cutoff


def reciprocal_rank(ranked: Sequence[str], relevant: set[str]) -> float:
    """Reciprocal of the 1-based position of the first relevant item, or 0.0 if none."""
    for index, name in enumerate(ranked, start=1):
        if name in relevant:
            return 1.0 / index
    return 0.0


def success_at_k(ranked: Sequence[str], relevant: set[str], k: int) -> float:
    """Whether any relevant item appears in the top-k ranked items (binary hit-rate).

    Unlike precision@k, this is not capped by a small relevant set: a query with only one
    relevant item can still score 1.0. Returns 0.0 when there is no hit in the top-k.
    """
    return 1.0 if precision_at_k(ranked, relevant, k) > 0 else 0.0


def recall_at_k(ranked: Sequence[str], relevant: set[str], k: int) -> float:
    """Fraction of the relevant items that appear in the top-k ranked items.

    The denominator is the size of the relevant set, so a short result list is penalised
    for missing relevant items. Returns 0.0 when there are no relevant items.
    """
    if not relevant:
        return 0.0
    hits = sum(1 for name in ranked[:k] if name in relevant)
    return hits / len(relevant)


def ndcg_at_k(ranked: Sequence[str], relevant: set[str], k: int) -> float:
    """Normalised discounted cumulative gain over the top-k ranked items (binary relevance).

    Each relevant item contributes ``1 / log2(rank + 1)`` at its 1-based rank; the sum is
    normalised by the ideal DCG (every relevant item ranked first). Returns 0.0 when there
    are no relevant items or no ideal gain.
    """
    if not relevant:
        return 0.0
    dcg = sum(1.0 / math.log2(index + 1) for index, name in enumerate(ranked[:k], start=1) if name in relevant)
    ideal_hits = min(len(relevant), k)
    idcg = sum(1.0 / math.log2(index + 1) for index in range(1, ideal_hits + 1))
    return dcg / idcg if idcg else 0.0


@dataclass(frozen=True)
class LabelledQuery:
    """One recorded retrieval: the query, its ranked entity names, and the used (relevant) set."""

    project: str | None
    query: str
    ranked: list[str]
    relevant: set[str]


@dataclass(frozen=True)
class EvalReport:
    """Aggregate ranking quality over the labelled queries with at least one relevant hit."""

    query_count: int
    mean_precision_at_k: float
    mrr: float
    mean_recall_at_k: float
    mean_ndcg_at_k: float
    mean_success_at_k: float
    k: int


def iter_labelled_queries(
    db: Storage, since: str | None = None, min_content_tokens: int = 0
) -> Iterator[LabelledQuery]:
    """Reconstruct each recorded retrieval from ``surfaced_entities`` as a labelled query.

    Hits are grouped by ``retrieval_id`` and ordered by their stored rank; the relevance
    label is the set of surfaced entities that were subsequently used (``used_at`` set). A
    cross-project search re-runs against all projects, so its query scope is ``None``. When
    ``since`` is given (a relative '30m'/'1h'/'7d'/'2w'/'3mo' or ISO date string), only
    retrievals surfaced on or after that instant are included. When ``min_content_tokens`` is
    given, queries with fewer whitespace-separated tokens than that (e.g. the single word
    "task") are excluded, since a degenerate query is unrankable regardless of ranking quality.

    Yields:
        Each retrieval as a `LabelledQuery`, in `retrieval_id` order.
    """
    sql = "SELECT retrieval_id, project, query, tool, entity_name, rank, used_at FROM surfaced_entities "
    params: list[str] = []
    if since is not None:
        sql += "WHERE datetime(surfaced_at) >= datetime(?) "
        params.append(parse_date(since))
    sql += "ORDER BY retrieval_id, rank"
    rows = db.connection.query_all(sql, params)

    grouped: dict[str, list[sqlite3.Row]] = {}
    for row in rows:
        grouped.setdefault(row["retrieval_id"], []).append(row)

    for hits in grouped.values():
        first = hits[0]
        if len(first["query"].split()) < min_content_tokens:
            continue
        project = None if first["tool"] == _ALL_PROJECTS_TOOL else first["project"]
        yield LabelledQuery(
            project=project,
            query=first["query"],
            ranked=[hit["entity_name"] for hit in hits],
            relevant={hit["entity_name"] for hit in hits if hit["used_at"] is not None},
        )


def _replayed_names(db: Storage, k: int, now: datetime | None, labelled: LabelledQuery) -> list[str]:
    """Re-run ``labelled`` against the current graph and return the entity names in rank order."""
    result = db.reads.search(labelled.project, labelled.query, limit=max(k, len(labelled.ranked)), now=now)
    return [entity.name for entity in result["entities"]]


def evaluate(
    db: Storage,
    k: int = 10,
    since: str | None = None,
    min_content_tokens: int = 0,
    now: datetime | None = None,
    *,
    ranker: Callable[[LabelledQuery], list[str]] | None = None,
    include: Callable[[LabelledQuery], bool] | None = None,
) -> EvalReport:
    """Score current ranking quality by replaying each labelled query against the live graph.

    For every recorded retrieval that has at least one used (relevant) entity, the query is
    re-run on the current graph and scored with precision@k, reciprocal rank, recall@k, and
    nDCG@k against that used set. Returns the mean of each metric over those queries; a graph
    with no usable labels yields an all-zero report. When ``since`` is given, only retrievals
    surfaced on or after that instant are scored. When ``min_content_tokens`` is given,
    degenerate short queries are excluded from the labelled set (see ``iter_labelled_queries``).
    ``now`` is forwarded to every replayed search as the instant recency decay is measured
    from, so a fixed graph yields identical metrics on any day. It defaults to the current time,
    read once so every search of the run shares it. ``ranker``, when given, supplies
    each query's ranked names in place of the built-in replay, and ``now`` then does not apply.
    ``include``, when given, scores only the labelled queries it returns True for.
    """
    precisions: list[float] = []
    reciprocal_ranks: list[float] = []
    recalls: list[float] = []
    ndcgs: list[float] = []
    successes: list[float] = []
    rank = ranker or functools.partial(_replayed_names, db, k, now or datetime.now(tz=UTC))
    for labelled in iter_labelled_queries(db, since, min_content_tokens):
        if not labelled.relevant or (include is not None and not include(labelled)):
            continue
        ranked_now = rank(labelled)
        precisions.append(precision_at_k(ranked_now, labelled.relevant, k))
        reciprocal_ranks.append(reciprocal_rank(ranked_now, labelled.relevant))
        recalls.append(recall_at_k(ranked_now, labelled.relevant, k))
        ndcgs.append(ndcg_at_k(ranked_now, labelled.relevant, k))
        successes.append(success_at_k(ranked_now, labelled.relevant, k))

    count = len(precisions)
    if count == 0:
        return EvalReport(
            query_count=0,
            mean_precision_at_k=0.0,
            mrr=0.0,
            mean_recall_at_k=0.0,
            mean_ndcg_at_k=0.0,
            mean_success_at_k=0.0,
            k=k,
        )
    return EvalReport(
        query_count=count,
        mean_precision_at_k=sum(precisions) / count,
        mrr=sum(reciprocal_ranks) / count,
        mean_recall_at_k=sum(recalls) / count,
        mean_ndcg_at_k=sum(ndcgs) / count,
        mean_success_at_k=sum(successes) / count,
        k=k,
    )


def _evaluate_readonly(db_path: Path, k: int, since: str | None, min_content_tokens: int) -> EvalReport:
    """Run ``evaluate()`` against a dedicated read-only connection to ``db_path``.

    Intended to run off the event-loop thread (see ``evaluate_cached_async``): opens its
    own connection rather than reusing the caller's, since sqlite connections are
    thread-bound, and closes it before returning regardless of outcome.
    """
    readonly_db = open_readonly(db_path)
    try:
        return evaluate(readonly_db, k=k, since=since, min_content_tokens=min_content_tokens)
    finally:
        readonly_db.connection.close()


_CacheKey = tuple[int, str | None, int]

_locks: dict[_CacheKey, asyncio.Lock] = {}


def _get_lock(key: _CacheKey) -> asyncio.Lock:
    """Return the single-flight lock for ``key``, creating it if this is the first miss."""
    lock = _locks.get(key)
    if lock is None:
        lock = asyncio.Lock()
        _locks[key] = lock
    return lock


def _cache_get(key: _CacheKey) -> EvalReport | None:
    """Return the cached report for ``key`` if present and within TTL, else None."""
    cached = _cache.get(key)
    if cached is None:
        return None
    report, cached_at = cached
    if time.monotonic() - cached_at < get_eval_cache_ttl_seconds():
        return report
    return None


def _cache_put(key: _CacheKey, report: EvalReport) -> None:
    _cache[key] = (report, time.monotonic())


async def evaluate_cached_async(
    db: Storage, k: int = 10, since: str | None = None, min_content_tokens: int = 0
) -> EvalReport:
    """Return ``evaluate()``'s result, cached for the ``eval_cache_ttl_seconds`` setting.

    ``evaluate()`` re-runs a live search per historical labelled query, so its cost scales with
    query history size. This wraps it in a module-level cache keyed by (k, since,
    min_content_tokens) so repeated requests within the TTL are free; a cache miss or expiry
    recomputes and refreshes the entry.

    A miss runs ``evaluate()`` via ``asyncio.to_thread`` against a dedicated read-only connection
    (see ``_evaluate_readonly``) rather than blocking the event loop. Concurrent misses for
    the same key single-flight through a per-key ``asyncio.Lock``: only the first waiter
    computes, the rest see the freshly-populated cache once the lock releases.
    """
    key = (k, since, min_content_tokens)
    cached = _cache_get(key)
    if cached is not None:
        return cached
    async with _get_lock(key):
        cached = _cache_get(key)
        if cached is not None:
            return cached
        report = await asyncio.to_thread(_evaluate_readonly, db.connection.path, k, since, min_content_tokens)
        _cache_put(key, report)
        return report


def clear_cache() -> None:
    """Reset the eval-report cache and single-flight locks (for test isolation)."""
    _cache.clear()
    _locks.clear()
