"""Compare two rankers on public BEIR retrieval datasets.

Each corpus document becomes one entity (title as name, text as its observation) in a scratch
database, and each test query runs through the real search path under both rankers. A ranker spec
is ``W`` (bm25 weights, e.g. ``10,1,1,1``), ``dense[:model]`` or ``W+dense``. ``W+dense`` fuses both rankings.
A dense ranker needs the ``semantic`` extra and its embedding time counts towards the index seconds.
Prints per-dataset and pooled nDCG@10, recall@10 and MRR, with a paired bootstrap 95% confidence
interval on the per-query difference, plus p50/p95 search milliseconds and index seconds.
Datasets download once into the cache directory.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
import io
import json
from pathlib import Path
import random
import re
import statistics
import tempfile
import time
import urllib.request
import zipfile

from mcp_memory import semantic
from mcp_memory.eval import ndcg_at_k, recall_at_k, reciprocal_rank
from mcp_memory.storage import Storage, open_writable
from mcp_memory.storage.operations import reads

_URL = "https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/{}.zip"
_DATASETS = ("scifact", "nfcorpus", "arguana", "scidocs")
_K = 10
_NOW = datetime(2026, 1, 1, tzinfo=UTC)
_BOOTSTRAP_SAMPLES = 2000
_PROJECT = "bench"
_WEIGHTS = re.compile(r"bm25\(entities_fts, ([^)]*)\)")
_METRICS = ("ndcg", "recall", "mrr")
_WEIGHT_SPEC = re.compile(r"\s*\d+(\.\d+)?([\s,]+\d+(\.\d+)?){3}\s*")

Scores = dict[str, tuple[float, float, float]]


@dataclass(frozen=True)
class Run:
    """One ranker's per-query scores and search times in milliseconds."""

    scores: Scores
    millis: list[float]


@dataclass(frozen=True)
class PairedMetric:
    """Mean of one metric under each ranker, and the paired difference's bootstrap 95% CI."""

    base: float
    head: float
    low: float
    high: float
    wins: int
    losses: int


@dataclass(frozen=True)
class Comparison:
    """One dataset's (or the pooled) paired comparison."""

    query_count: int
    metrics: dict[str, PairedMetric]
    base_ms: tuple[float, float]
    head_ms: tuple[float, float]
    index_seconds: float


@dataclass(frozen=True)
class Ranker:
    """A parsed ranker spec: bm25 ``weights``, an embedding ``model``, or both for a fused one."""

    weights: str | None = None
    model: str | None = None


def parse_ranker(spec: str) -> Ranker:
    """Return the ranker a spec names, exiting with a message for an unsupported or malformed spec."""
    dense = re.fullmatch(r"dense(?::(\S+))?", spec)
    if dense:
        return Ranker(model=dense.group(1) or semantic.DEFAULT_MODEL)
    hybrid = re.fullmatch(r"(.*)\+dense(?::(\S+))?", spec)
    if hybrid:
        spec, model = hybrid.groups()
    else:
        model = None
    if not _WEIGHT_SPEC.fullmatch(spec):
        raise SystemExit(f"ranker {spec!r}: expected W (four bm25 weights), dense[:model] or W+dense")
    return Ranker(
        weights=", ".join(spec.replace(",", " ").split()), model=(model or semantic.DEFAULT_MODEL) if hybrid else None
    )


def _percentiles(millis: list[float]) -> tuple[float, float]:
    cuts = statistics.quantiles(millis, n=100, method="inclusive") if len(millis) > 1 else millis * 99
    return cuts[49], cuts[94]


def _dataset(directory: Path) -> tuple[list[dict[str, str]], dict[str, str], dict[str, set[str]]]:
    docs = [json.loads(line) for line in (directory / "corpus.jsonl").read_text().splitlines()]
    queries = {q["_id"]: q["text"] for q in map(json.loads, (directory / "queries.jsonl").read_text().splitlines())}
    qrels: dict[str, set[str]] = {}
    for line in (directory / "qrels" / "test.tsv").read_text().splitlines()[1:]:
        qid, doc_id, score = line.split("\t")
        if int(score) > 0:
            qrels.setdefault(qid, set()).add(doc_id)
    return docs, queries, qrels


def _names(docs: list[dict[str, str]]) -> list[str]:
    """Return each doc's entity name: its title, suffixed with its id where the title repeats."""
    seen: set[str] = set()
    out = []
    for doc in docs:
        title = " ".join(doc.get("title", "").split()) or doc["_id"]
        name = title if title not in seen else f"{title} ({doc['_id']})"
        seen.add(name)
        out.append(name)
    return out


def _populate(db: Storage, docs: list[dict[str, str]], names: list[str]) -> None:
    entities = [
        {"name": name, "entityType": "doc", "observations": [" ".join(doc["text"].split()) or "-"]}
        for name, doc in zip(names, docs, strict=True)
    ]
    for start in range(0, len(entities), 500):
        db.entities.create(_PROJECT, entities[start : start + 500])


def _score(
    db: Storage,
    names: dict[str, str],
    queries: dict[str, str],
    qrels: dict[str, set[str]],
    ranker: Ranker,
    embedder: semantic.Embedder | None,
) -> Run:
    original = reads._SEARCH_SQL
    if ranker.weights:
        reads._SEARCH_SQL = _WEIGHTS.sub(f"bm25(entities_fts, {ranker.weights})", original)
    try:
        scores: Scores = {}
        millis = []
        for qid, relevant in qrels.items():
            started = time.perf_counter()
            if ranker.model and ranker.weights:
                assert embedder
                found = semantic.fused_names(db, embedder, ranker.model, _PROJECT, queries[qid], limit=_K, now=_NOW)
            elif ranker.model:
                assert embedder
                found = [
                    n for n, _ in semantic.dense_search(db, embedder, ranker.model, _PROJECT, queries[qid], limit=_K)
                ]
            else:
                found = [
                    entity.name for entity in db.reads.search(_PROJECT, queries[qid], limit=_K, now=_NOW)["entities"]
                ]
            millis.append((time.perf_counter() - started) * 1000)
            ranked = [names[name] for name in found]
            scores[qid] = (
                ndcg_at_k(ranked, relevant, _K),
                recall_at_k(ranked, relevant, _K),
                reciprocal_rank(ranked, relevant),
            )
        return Run(scores, millis)
    finally:
        reads._SEARCH_SQL = original


def _paired(base_run: Run, head_run: Run, index_seconds: float) -> Comparison:
    base, head = base_run.scores, head_run.scores
    rng = random.Random(0)
    metrics = {}
    for index, metric in enumerate(_METRICS):
        diffs = [head[q][index] - base[q][index] for q in base]
        boots = sorted(statistics.fmean(rng.choices(diffs, k=len(diffs))) for _ in range(_BOOTSTRAP_SAMPLES))
        tail = _BOOTSTRAP_SAMPLES // 40
        metrics[metric] = PairedMetric(
            base=statistics.fmean(v[index] for v in base.values()),
            head=statistics.fmean(v[index] for v in head.values()),
            low=boots[tail],
            high=boots[-tail - 1],
            wins=sum(d > 0 for d in diffs),
            losses=sum(d < 0 for d in diffs),
        )
    return Comparison(
        query_count=len(base),
        metrics=metrics,
        base_ms=_percentiles(base_run.millis),
        head_ms=_percentiles(head_run.millis),
        index_seconds=index_seconds,
    )


def _runs(
    directory: Path, base: Ranker, head: Ranker, make_embedder: Callable[[str], semantic.Embedder]
) -> tuple[Run, Run, float]:
    docs, queries, qrels = _dataset(directory)
    names = _names(docs)
    embedders = {r.model: make_embedder(r.model) for r in (base, head) if r.model}
    with tempfile.TemporaryDirectory() as scratch:
        db = open_writable(Path(scratch) / "bench.db")
        try:
            started = time.perf_counter()
            _populate(db, docs, names)
            for model, embedder in embedders.items():
                semantic.embed_entities(db, embedder, model)
            index_seconds = time.perf_counter() - started
            by_name: dict[str, str] = dict(zip(names, (doc["_id"] for doc in docs), strict=True))
            return (
                _score(db, by_name, queries, qrels, base, embedders.get(base.model)),
                _score(db, by_name, queries, qrels, head, embedders.get(head.model)),
                index_seconds,
            )
        finally:
            db.connection.close()


def compare(
    directory: Path,
    base: str,
    head: str,
    make_embedder: Callable[[str], semantic.Embedder] = semantic.fastembed_embedder,
) -> Comparison:
    """Score one BEIR-format dataset under the ``base`` and ``head`` ranker specs."""
    return _paired(*_runs(directory, parse_ranker(base), parse_ranker(head), make_embedder))


def _download(name: str, cache: Path) -> Path:
    if not (cache / name / "corpus.jsonl").exists():
        with urllib.request.urlopen(_URL.format(name)) as response:  # ruff: ignore[suspicious-url-open-usage] - fixed https URL
            zipfile.ZipFile(io.BytesIO(response.read())).extractall(cache)
    return cache / name


def _line(label: str, result: Comparison) -> str:
    parts = [
        f"{metric} {m.base:.4f}->{m.head:.4f} 95%CI[{m.low:+.4f},{m.high:+.4f}] w/l {m.wins}/{m.losses}"
        for metric, m in result.metrics.items()
    ]
    millis = [f"{ms[0]:.1f}/{ms[1]:.1f}" for ms in (result.base_ms, result.head_ms)]
    parts.append(f"ms p50/p95 {millis[0]}->{millis[1]} | index {result.index_seconds:.1f}s")
    return f"{label:9} q={result.query_count:5} | " + " | ".join(parts)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    current = _WEIGHTS.search(reads._SEARCH_SQL)
    parser.add_argument(
        "--base",
        required=True,
        help="ranker: bm25 weights for name,entity_type,observations,project (e.g. 10,1,1,1), dense[:model] or W+dense",
    )
    parser.add_argument(
        "--head", default=current.group(1) if current else None, help="ranker, default: the current weights"
    )
    parser.add_argument("--cache", type=Path, default=Path.home() / ".cache" / "mcp-memory-beir")
    parser.add_argument("datasets", nargs="*", default=list(_DATASETS))
    args = parser.parse_args(argv)
    base_ranker, head_ranker = parse_ranker(args.base), parse_ranker(args.head)
    pooled_base, pooled_head = Run({}, []), Run({}, [])
    pooled_index = 0.0
    for name in args.datasets:
        base, head, index_seconds = _runs(
            _download(name, args.cache), base_ranker, head_ranker, semantic.fastembed_embedder
        )
        print(_line(name, _paired(base, head, index_seconds)), flush=True)
        for pooled, run in ((pooled_base, base), (pooled_head, head)):
            pooled.scores.update({f"{name}:{q}": v for q, v in run.scores.items()})
            pooled.millis.extend(run.millis)
        pooled_index += index_seconds
    if len(args.datasets) > 1:
        print(_line("pooled", _paired(pooled_base, pooled_head, pooled_index)))


if __name__ == "__main__":
    main()
