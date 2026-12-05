"""Compare two BM25 column-weight sets on public BEIR retrieval datasets.

Each corpus document becomes one entity (title as name, text as its observation) in a scratch
database, and each test query runs through the real search path under both weight sets. Prints
per-dataset and pooled nDCG@10, recall@10 and MRR, with a paired bootstrap 95% confidence
interval on the per-query difference. Datasets download once into the cache directory.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import UTC, datetime
import io
import json
from pathlib import Path
import random
import re
import statistics
import tempfile
import urllib.request
import zipfile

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

Scores = dict[str, tuple[float, float, float]]


@dataclass(frozen=True)
class PairedMetric:
    """Mean of one metric under each weight set, and the paired difference's bootstrap 95% CI."""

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
    db: Storage, names: dict[str, str], queries: dict[str, str], qrels: dict[str, set[str]], weights: str
) -> Scores:
    original = reads._SEARCH_SQL
    reads._SEARCH_SQL = _WEIGHTS.sub(f"bm25(entities_fts, {weights})", original)
    try:
        scores: Scores = {}
        for qid, relevant in qrels.items():
            found = db.reads.search(_PROJECT, queries[qid], limit=_K, now=_NOW)["entities"]
            ranked = [names[entity.name] for entity in found]
            scores[qid] = (
                ndcg_at_k(ranked, relevant, _K),
                recall_at_k(ranked, relevant, _K),
                reciprocal_rank(ranked, relevant),
            )
        return scores
    finally:
        reads._SEARCH_SQL = original


def _paired(base: Scores, head: Scores) -> Comparison:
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
    return Comparison(query_count=len(base), metrics=metrics)


def _scores(directory: Path, base: str, head: str) -> tuple[Scores, Scores]:
    docs, queries, qrels = _dataset(directory)
    names = _names(docs)
    with tempfile.TemporaryDirectory() as scratch:
        db = open_writable(Path(scratch) / "bench.db")
        try:
            _populate(db, docs, names)
            by_name = dict(zip(names, (doc["_id"] for doc in docs), strict=True))
            return _score(db, by_name, queries, qrels, base), _score(db, by_name, queries, qrels, head)
        finally:
            db.connection.close()


def compare(directory: Path, base: str, head: str) -> Comparison:
    """Score one BEIR-format dataset under the ``base`` and ``head`` bm25 weight strings."""
    return _paired(*_scores(directory, base, head))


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
    return f"{label:9} q={result.query_count:5} | " + " | ".join(parts)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    current = _WEIGHTS.search(reads._SEARCH_SQL)
    parser.add_argument(
        "--base", required=True, help="bm25 weights for name,entity_type,observations,project, e.g. 10,1,1,1"
    )
    parser.add_argument("--head", default=current.group(1) if current else None, help="default: the current weights")
    parser.add_argument("--cache", type=Path, default=Path.home() / ".cache" / "mcp-memory-beir")
    parser.add_argument("datasets", nargs="*", default=list(_DATASETS))
    args = parser.parse_args(argv)
    base_weights, head_weights = (", ".join(w.replace(",", " ").split()) for w in (args.base, args.head))
    pooled_base: Scores = {}
    pooled_head: Scores = {}
    for name in args.datasets:
        base, head = _scores(_download(name, args.cache), base_weights, head_weights)
        print(_line(name, _paired(base, head)), flush=True)
        pooled_base |= {f"{name}:{q}": v for q, v in base.items()}
        pooled_head |= {f"{name}:{q}": v for q, v in head.items()}
    if len(args.datasets) > 1:
        print(_line("pooled", _paired(pooled_base, pooled_head)))


if __name__ == "__main__":
    main()
