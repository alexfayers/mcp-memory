"""Token-efficiency payload-size measurement tests.

Measures the serialized-JSON byte size of tool responses on seeded synthetic databases -
a deterministic proxy for token cost. Coupled to no live state.
"""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING

import pytest

from mcp_memory import payload, server
from mcp_memory.models import Relation
from mcp_memory.storage import open_writable

from . import SeedEntity, seed_store

if TYPE_CHECKING:
    from pathlib import Path

    from mcp_memory.storage import Storage


class TestPayloadSize:
    def test_payload_size_of_empty_result_is_small(self) -> None:
        size = payload.payload_size({"entities": [], "relations": []})
        assert size > 0
        assert size < 60

    def test_payload_size_grows_with_more_entities(self, tmp_path: Path) -> None:
        small_db = open_writable(tmp_path / "small.db")
        seed_store(small_db, "proj", [SeedEntity("task/one", ["alpha beta"])])
        small_size = payload.payload_size(small_db.reads.search("proj", "alpha", limit=10))

        large_db = open_writable(tmp_path / "large.db")
        seed_store(
            large_db,
            "proj",
            [SeedEntity(f"task/n-{i}", ["alpha beta"]) for i in range(5)],
        )
        large_size = payload.payload_size(large_db.reads.search("proj", "alpha", limit=10))

        assert large_size > small_size

    def test_payload_size_serializes_dataclasses(self, store: Storage) -> None:
        seed_store(store, "proj", [SeedEntity("task/a", ["observation content"])])
        size = payload.payload_size(store.reads.search("proj", "observation", limit=10))
        assert size > 0

    def test_payload_size_raises_on_unserializable(self) -> None:
        with pytest.raises(TypeError):
            payload.payload_size(object())

    def test_payload_size_counts_utf8_bytes_not_chars(self) -> None:
        ascii_size = payload.payload_size({"o": "aaaa"})
        multibyte_size = payload.payload_size({"o": "\u00e9\u00e9\u00e9\u00e9"})
        assert multibyte_size > ascii_size


def _long_observations() -> list[str]:
    return ["cache eviction ttl strategy for the distributed layer " * 6 for _ in range(10)]


class TestObservationBudget:
    def test_budget_cuts_bytes_versus_unlimited(self, store: Storage) -> None:
        seed_store(store, "proj", [SeedEntity("task/cache", _long_observations())])

        budgeted = payload.payload_size(store.reads.search("proj", "cache", max_observation_chars=2000))
        unlimited = payload.payload_size(store.reads.search("proj", "cache", max_observation_chars=-1))

        assert budgeted < unlimited

    def test_budget_is_middle_ground_between_compact_and_unlimited(self, store: Storage) -> None:
        seed_store(store, "proj", [SeedEntity("task/cache", _long_observations())])

        compact = payload.payload_size(store.reads.search("proj", "cache", compact=True))
        budgeted = payload.payload_size(store.reads.search("proj", "cache", max_observation_chars=2000))
        unlimited = payload.payload_size(store.reads.search("proj", "cache", max_observation_chars=-1))

        assert compact < budgeted < unlimited

    def test_zero_budget_is_smallest_non_compact_result(self, store: Storage) -> None:
        seed_store(store, "proj", [SeedEntity("task/cache", _long_observations())])

        compact = payload.payload_size(store.reads.search("proj", "cache", compact=True))
        zero = payload.payload_size(store.reads.search("proj", "cache", max_observation_chars=0))
        default = payload.payload_size(store.reads.search("proj", "cache"))

        assert compact < zero < default

    def test_get_entity_with_relations_budget_cuts_bytes(self, store: Storage) -> None:
        obs = _long_observations()
        seed_store(
            store,
            "proj",
            [
                SeedEntity("task/primary", obs),
                SeedEntity("task/related-a", obs),
                SeedEntity("task/related-b", obs),
            ],
        )
        store.relations.create(
            "proj",
            [
                Relation("task/primary", "task/related-a", "relates-to"),
                Relation("task/primary", "task/related-b", "relates-to"),
            ],
        )

        budgeted = payload.payload_size(
            store.reads.get_entity_with_relations("proj", "task/primary", max_observation_chars=2000)
        )
        unlimited = payload.payload_size(
            store.reads.get_entity_with_relations("proj", "task/primary", max_observation_chars=-1)
        )

        assert budgeted < unlimited


class TestToolResultWireFormat:
    def test_tool_result_text_is_compact_json(self, store: Storage, monkeypatch: pytest.MonkeyPatch) -> None:
        seed_store(store, "proj", [SeedEntity("task/a", ["one", "two"])])
        monkeypatch.setattr(server, "_db", store)

        result = asyncio.run(server.mcp.call_tool("read_graph", {"project": "proj"}))

        text = result.content[0].text  # type: ignore[union-attr]
        assert "\n" not in text
        assert len(text.encode("utf-8")) == payload.payload_size(json.loads(text))
