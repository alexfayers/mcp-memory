"""Search ranking weights."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mcp_memory.storage import Storage


class TestSearchRanking:
    def test_observation_match_outranks_entity_type_match(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {"name": "a", "entityType": "audit", "observations": ["shelf counts"]},
                {"name": "b", "entityType": "task", "observations": ["audit shelf counts"]},
            ],
        )
        result = store.reads.search("proj", "audit")
        assert [e.name for e in result["entities"]] == ["b", "a"]
