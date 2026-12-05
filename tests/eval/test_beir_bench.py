"""Tests for the BEIR column-weight benchmark."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest

from mcp_memory import semantic
from tests.eval import beir_bench
from tests.eval.beir_bench import compare, main, parse_ranker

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


def test_dump_writes_per_query_scores_of_the_checkouts_own_search(tmp_path: Path) -> None:
    _write_dataset(tmp_path / "toy")

    main(["--dump", str(tmp_path / "dump.json"), "--cache", str(tmp_path), "toy"])

    dump = json.loads((tmp_path / "dump.json").read_text())
    assert list(dump["toy"]["scores"]) == ["q1"]
    assert len(dump["toy"]["scores"]["q1"]) == 3
    assert len(dump["toy"]["millis"]) == 1


def test_dump_exits_incompatible_only_when_the_checkout_lacks_code_the_harness_calls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_dataset(tmp_path / "toy")
    argv = ["--dump", str(tmp_path / "dump.json"), "--cache", str(tmp_path), "toy"]

    def missing(*_: object) -> None:
        raise AttributeError("module has no attribute 'new_helper'")

    monkeypatch.setattr(beir_bench, "_runs", missing)
    with pytest.raises(SystemExit) as incompatible:
        main(argv)
    assert incompatible.value.code == beir_bench.INCOMPATIBLE_EXIT

    def offline(*_: object) -> None:
        raise OSError("download failed")

    monkeypatch.setattr(beir_bench, "_runs", offline)
    with pytest.raises(OSError, match="download failed"):
        main(argv)


def _write_dump(path: Path, ndcgs: list[float]) -> str:
    scores = {f"q{i}": [n, n, n] for i, n in enumerate(ndcgs)}
    path.write_text(
        json.dumps({"toy": {"scores": scores, "millis": [1.0] * len(ndcgs), "index_seconds": 1.0}}), encoding="utf-8"
    )
    return str(path)


def test_compare_dumps_fails_when_pooled_ndcg_drops(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    base = _write_dump(tmp_path / "base.json", [1.0] * 20)
    head = _write_dump(tmp_path / "head.json", [0.5] * 20)

    with pytest.raises(SystemExit, match="nDCG@10"):
        main(["--compare", base, head])

    assert "toy" in capsys.readouterr().out


def test_compare_dumps_names_the_datasets_and_queries_it_skips(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write_dump(tmp_path / "base.json", [1.0] * 20)
    base = json.loads((tmp_path / "base.json").read_text())
    base["extra"] = base["toy"]
    base["toy"]["scores"]["q-gone"] = [1.0, 1.0, 1.0]
    (tmp_path / "base.json").write_text(json.dumps(base), encoding="utf-8")
    head = _write_dump(tmp_path / "head.json", [1.0] * 20)

    main(["--compare", str(tmp_path / "base.json"), head])

    out = capsys.readouterr().out
    assert "extra" in out
    assert "q-gone" in out


def test_compare_dumps_fails_when_no_dataset_is_shared(tmp_path: Path) -> None:
    base = _write_dump(tmp_path / "base.json", [1.0] * 20)
    head = tmp_path / "head.json"
    head.write_text(json.dumps({"other": json.loads((tmp_path / "base.json").read_text())["toy"]}), encoding="utf-8")

    with pytest.raises(SystemExit, match="no dataset"):
        main(["--compare", base, str(head)])


def test_compare_dumps_passes_an_accepted_drop_or_a_gain(tmp_path: Path) -> None:
    base = _write_dump(tmp_path / "base.json", [0.5] * 20)
    head = _write_dump(tmp_path / "head.json", [1.0] * 20)

    main(["--compare", base, head])
    main(["--compare", head, base, "--allow-ranking-drop"])


def test_compare_runs_a_hybrid_ranker_against_bm25(tmp_path: Path) -> None:
    _write_dataset(tmp_path / "toy")

    result = compare(tmp_path / "toy", base="10,1,1,1", head="10,1,1,1+dense:toy", make_embedder=_keyword_embedder)

    assert result.query_count == 1
    assert result.metrics["mrr"].head in {0.5, 1.0}
