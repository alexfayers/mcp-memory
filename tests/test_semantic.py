"""Tests for the opt-in embedding index and dense search."""

from __future__ import annotations

from typing import TYPE_CHECKING

from mcp_memory import semantic

if TYPE_CHECKING:
    from mcp_memory.storage import Storage

_AXES = ("kafka", "tomato")


def _embedder(texts: list[str]) -> list[list[float]]:
    return [[float(text.lower().count(axis)) + 0.01 for axis in _AXES] for text in texts]


def _seed(store: Storage) -> None:
    store.entities.create(
        "p",
        [
            {"name": "Broker", "entityType": "note", "observations": ["kafka kafka retention"]},
            {"name": "Garden", "entityType": "note", "observations": ["tomato plants"]},
        ],
    )


def test_embed_stores_each_entity_once_and_skips_already_embedded(store: Storage) -> None:
    _seed(store)

    assert semantic.embed_entities(store, _embedder, "m") == 2
    assert semantic.embed_entities(store, _embedder, "m") == 0


def test_embed_refreshes_only_entities_whose_text_changed(store: Storage) -> None:
    _seed(store)
    semantic.embed_entities(store, _embedder, "m")
    before = dict(semantic.dense_search(store, _embedder, "m", "p", "kafka", limit=2))
    store.observations.add("p", "Garden", ["kafka kafka kafka kafka"])

    assert semantic.embed_entities(store, _embedder, "m") == 1
    after = dict(semantic.dense_search(store, _embedder, "m", "p", "kafka", limit=2))
    assert after["Garden"] > before["Garden"]
    assert after["Broker"] == before["Broker"]


def test_dense_search_ranks_by_cosine_similarity(store: Storage) -> None:
    _seed(store)
    semantic.embed_entities(store, _embedder, "m")

    hits = semantic.dense_search(store, _embedder, "m", "p", "kafka", limit=2)

    assert [name for name, _ in hits] == ["Broker", "Garden"]
    assert hits[0][1] > hits[1][1]


def test_dense_search_ignores_entities_of_other_models_and_projects(store: Storage) -> None:
    _seed(store)
    semantic.embed_entities(store, _embedder, "other")

    assert semantic.dense_search(store, _embedder, "m", "p", "kafka", limit=2) == []


def test_fuse_rewards_agreement_between_rankings() -> None:
    assert semantic.fuse(["a", "b", "c"], ["c", "b", "d"]) == ["c", "b", "a", "d"]


def test_fused_names_adds_dense_only_hits_after_lexical_ones(store: Storage) -> None:
    store.entities.create(
        "p",
        [
            {"name": "Broker", "entityType": "note", "observations": ["kafka retention"]},
            {"name": "Garden", "entityType": "note", "observations": ["tomato plants"]},
        ],
    )
    semantic.embed_entities(store, _embedder, "m")

    assert semantic.fused_names(store, _embedder, "m", "p", "retention", limit=2) == ["Broker", "Garden"]
    assert semantic.fused_names(store, _embedder, "m", "p", "retention", limit=1) == ["Broker"]


def test_search_in_given_name_order_hydrates_those_entities(store: Storage) -> None:
    _seed(store)

    result = store.reads.search("p", "ignored", ordered_names=["Garden", "Broker"])

    assert [entity.name for entity in result["entities"]] == ["Garden", "Broker"]
