"""Tests for the BEIR column-weight benchmark."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from tests.eval.beir_bench import compare

if TYPE_CHECKING:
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
