"""Tests for the BEIR column-weight benchmark."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from mcp_memory import semantic
from tests.eval.beir_bench import compare, parse_ranker

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


def _write_dataset(root: Path) -> None:
    corpus = [
        {"_id": "d1", "title": "Kafka retention", "text": "Topic settings for brokers."},
        {"_id": "d2", "title": "Broker notes", "text": "Kafka retention kafka retention kafka retention."},
    ]
    (root / "qrels").mkdir(parents=True)
    (root / "corpus.jsonl").write_text("\n".join(map(json.dumps, corpus)))
    (root / "queries.jsonl").write_text(json.dumps({"_id": "q1", "text": "kafka retention"}))
    (root / "qrels" / "test.tsv").write_text("query-id\tcorpus-id\tscore\nq1\td1\t1\n")


def test_compare_scores_both_weight_sets_on_the_same_queries(tmp_path: Path) -> None:
    _write_dataset(tmp_path / "toy")

    result = compare(tmp_path / "toy", base="0.1, 1.0, 1.0, 1.0", head="100.0, 1.0, 1.0, 1.0")

    assert result.query_count == 1
    assert result.metrics["mrr"].base == 0.5
    assert result.metrics["mrr"].head == 1.0
    assert result.metrics["mrr"].wins == 1


def test_compare_reports_latency_and_index_time(tmp_path: Path) -> None:
    _write_dataset(tmp_path / "toy")

    result = compare(tmp_path / "toy", base="10,1,1,1", head="10,1,1,1")

    assert 0 < result.base_ms[0] <= result.base_ms[1]
    assert result.index_seconds > 0
    assert all(m.base == m.head and m.wins == m.losses == 0 for m in result.metrics.values())


def _keyword_embedder(_model: str) -> Callable[[list[str]], list[list[float]]]:
    return lambda texts: [
        [float("tomato" in text.lower()) + 0.01, float("kafka" in text.lower()) + 0.01] for text in texts
    ]


def test_compare_runs_a_dense_ranker_against_bm25(tmp_path: Path) -> None:
    _write_dataset(tmp_path / "toy")

    result = compare(tmp_path / "toy", base="0.1, 1.0, 1.0, 1.0", head="dense:toy", make_embedder=_keyword_embedder)

    assert result.query_count == 1
    assert result.metrics["mrr"].head in {0.5, 1.0}
    assert result.index_seconds > 0


def test_parse_ranker_reads_dense_models() -> None:
    assert parse_ranker("dense:some/model").model == "some/model"
    assert parse_ranker("dense").model == semantic.DEFAULT_MODEL
    assert parse_ranker("10,1,1,1").weights == "10, 1, 1, 1"


def test_parse_ranker_reads_hybrid_weights_and_model() -> None:
    ranker = parse_ranker("10,1,1,1+dense:some/model")

    assert (ranker.weights, ranker.model) == ("10, 1, 1, 1", "some/model")
    assert parse_ranker("10 1 1 1+dense").model == semantic.DEFAULT_MODEL


def test_compare_runs_a_hybrid_ranker_against_bm25(tmp_path: Path) -> None:
    _write_dataset(tmp_path / "toy")

    result = compare(tmp_path / "toy", base="10,1,1,1", head="10,1,1,1+dense:toy", make_embedder=_keyword_embedder)

    assert result.query_count == 1
    assert result.metrics["mrr"].head in {0.5, 1.0}
