"""Compare two rankers on public BEIR retrieval datasets.

Each corpus document becomes one entity (title as name, text as its observation) in a scratch
database, and each test query runs through the real search path under both rankers. A ranker spec
is ``W`` (bm25 weights, e.g. ``10,1,1,1``), ``dense[:model]`` or ``W+dense``. ``W+dense`` fuses both rankings.
A dense ranker needs the ``semantic`` extra and its embedding time counts towards the index seconds.
Prints per-dataset and pooled nDCG@10, recall@10 and MRR, with a paired bootstrap 95% confidence
interval on the per-query difference, plus p50/p95 search milliseconds and index seconds.
``--dump`` writes the per-query scores of the checkout's own search ranking to a file, and
``--compare`` compares two dumps (from different checkouts), exiting non-zero when the pooled
nDCG@10 interval lies wholly below zero, unless ``--allow-ranking-drop`` is given. ``--dump`` exits
with ``INCOMPATIBLE_EXIT`` when the checkout lacks code the harness calls.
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
import sys
import tempfile
import time
import urllib.request
import zipfile

from mcp_memory import semantic
from mcp_memory.eval import ndcg_at_k, recall_at_k, reciprocal_rank
from mcp_memory.storage import Storage, open_writable
from mcp_memory.storage.operations import reads

_URL = "https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/{}.zip"
_DOWNLOAD_TIMEOUT_SECONDS = 120
_DATASETS = ("scifact", "nfcorpus", "arguana", "scidocs")
_K = 10
_NOW = datetime(2026, 1, 1, tzinfo=UTC)
_BOOTSTRAP_SAMPLES = 2000
_PROJECT = "bench"
_WEIGHTS = re.compile(r"bm25\(entities_fts, ([^)]*)\)")
_METRICS = ("ndcg", "recall", "mrr")
INCOMPATIBLE_EXIT = 3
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
    directory: Path, rankers: tuple[Ranker, ...], make_embedder: Callable[[str], semantic.Embedder]
) -> tuple[list[Run], float]:
    docs, queries, qrels = _dataset(directory)
    names = _names(docs)
    embedders = {r.model: make_embedder(r.model) for r in rankers if r.model}
    with tempfile.TemporaryDirectory() as scratch:
        db = open_writable(Path(scratch) / "bench.db")
        try:
            started = time.perf_counter()
            _populate(db, docs, names)
            for model, embedder in embedders.items():
                semantic.embed_entities(db, embedder, model)
            index_seconds = time.perf_counter() - started
            by_name: dict[str, str] = dict(zip(names, (doc["_id"] for doc in docs), strict=True))
            return [_score(db, by_name, queries, qrels, r, embedders.get(r.model)) for r in rankers], index_seconds
        finally:
            db.connection.close()


def compare(
    directory: Path,
    base: str,
    head: str,
    make_embedder: Callable[[str], semantic.Embedder] = semantic.fastembed_embedder,
) -> Comparison:
    """Score one BEIR-format dataset under the ``base`` and ``head`` ranker specs."""
    (base_run, head_run), index_seconds = _runs(directory, (parse_ranker(base), parse_ranker(head)), make_embedder)
    return _paired(base_run, head_run, index_seconds)


def _download(name: str, cache: Path) -> Path:
    """Downloads a dataset once. It extracts into a staging folder first, so a concurrent run never reads a part."""
    corpus = cache / name / "corpus.jsonl"
    if not corpus.exists():
        with urllib.request.urlopen(_URL.format(name), timeout=_DOWNLOAD_TIMEOUT_SECONDS) as response:  # ruff: ignore[suspicious-url-open-usage] - fixed https URL
            archive = zipfile.ZipFile(io.BytesIO(response.read()))
        cache.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=cache) as staging:
            archive.extractall(staging)
            try:
                (Path(staging) / name).rename(cache / name)
            except OSError:
                if not corpus.exists():
                    raise
    return cache / name


def _line(label: str, result: Comparison) -> str:
    parts = [
        f"{metric} {m.base:.4f}->{m.head:.4f} 95%CI[{m.low:+.4f},{m.high:+.4f}] w/l {m.wins}/{m.losses}"
        for metric, m in result.metrics.items()
    ]
    millis = [f"{ms[0]:.1f}/{ms[1]:.1f}" for ms in (result.base_ms, result.head_ms)]
    parts.append(f"ms p50/p95 {millis[0]}->{millis[1]} | index {result.index_seconds:.1f}s")
    return f"{label:9} q={result.query_count:5} | " + " | ".join(parts)


def _pool(pooled: Run, name: str, run: Run) -> None:
    pooled.scores.update({f"{name}:{q}": v for q, v in run.scores.items()})
    pooled.millis.extend(run.millis)


def _dump(datasets: list[str], cache: Path, out: Path) -> None:
    dump = {}
    for name in datasets:
        print(f"{name}: scoring into {out.name}", file=sys.stderr, flush=True)
        (run,), seconds = _runs(_download(name, cache), (Ranker(),), semantic.fastembed_embedder)
        dump[name] = {"scores": run.scores, "millis": run.millis, "index_seconds": seconds}
    out.write_text(json.dumps(dump), encoding="utf-8")


def _compare_dumps(base_path: Path, head_path: Path, allow_drop: bool) -> None:
    base, head = (json.loads(path.read_text(encoding="utf-8")) for path in (base_path, head_path))
    pooled_base, pooled_head = Run({}, []), Run({}, [])
    pooled_index = 0.0
    datasets = base.keys() & head.keys()
    if not datasets:
        raise SystemExit("no dataset is in both dumps")
    for name in sorted(base.keys() ^ head.keys()):
        print(f"skipped {name}: only in one dump")
    for name in sorted(datasets):
        base_queries, head_queries = base[name]["scores"].keys(), head[name]["scores"].keys()
        shared = base_queries & head_queries
        if skipped := sorted(base_queries ^ head_queries):
            print(f"skipped {name} queries only in one dump: {', '.join(skipped)}")
        runs = [Run({q: tuple(d[name]["scores"][q]) for q in shared}, d[name]["millis"]) for d in (base, head)]
        print(_line(name, _paired(*runs, head[name]["index_seconds"])))
        _pool(pooled_base, name, runs[0])
        _pool(pooled_head, name, runs[1])
        pooled_index += head[name]["index_seconds"]
    pooled = _paired(pooled_base, pooled_head, pooled_index)
    print(_line("pooled", pooled))
    if pooled.metrics["ndcg"].high < 0 and not allow_drop:
        raise SystemExit("pooled nDCG@10 dropped: its 95% interval lies wholly below zero")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    current = _WEIGHTS.search(reads._SEARCH_SQL)
    parser.add_argument("--dump", type=Path, help="write this checkout's per-query scores to this file")
    parser.add_argument("--compare", type=Path, nargs=2, metavar=("BASE", "HEAD"), help="compare two dump files")
    parser.add_argument("--allow-ranking-drop", action="store_true", help="with --compare, do not fail on a drop")
    parser.add_argument(
        "--base",
        help="ranker: bm25 weights for name,entity_type,observations,project (e.g. 10,1,1,1), dense[:model] or W+dense",
    )
    parser.add_argument(
        "--head", default=current.group(1) if current else None, help="ranker, default: the current weights"
    )
    parser.add_argument("--cache", type=Path, default=Path.home() / ".cache" / "mcp-memory-beir")
    parser.add_argument("datasets", nargs="*", default=list(_DATASETS))
    args = parser.parse_args(argv)
    if args.compare:
        _compare_dumps(*args.compare, allow_drop=args.allow_ranking_drop)
        return
    if args.dump:
        try:
            _dump(args.datasets, args.cache, args.dump)
        except AttributeError as error:
            print(f"this checkout lacks code the harness calls: {error}", file=sys.stderr)
            raise SystemExit(INCOMPATIBLE_EXIT) from error
        return
    if not args.base:
        parser.error("--base is required unless --dump or --compare is given")
    rankers = (parse_ranker(args.base), parse_ranker(args.head))
    pooled_base, pooled_head = Run({}, []), Run({}, [])
    pooled_index = 0.0
    for name in args.datasets:
        (base, head), index_seconds = _runs(_download(name, args.cache), rankers, semantic.fastembed_embedder)
        print(_line(name, _paired(base, head, index_seconds)), flush=True)
        _pool(pooled_base, name, base)
        _pool(pooled_head, name, head)
        pooled_index += index_seconds
    if len(args.datasets) > 1:
        print(_line("pooled", _paired(pooled_base, pooled_head, pooled_index)))


if __name__ == "__main__":
    main()
