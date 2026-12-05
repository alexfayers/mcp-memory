"""Reads of the URLs an entity links to."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mcp_memory.storage.connection import Connection


def entity_links(connection: Connection, entity_id: int) -> list[str]:
    """Return an entity's link URLs in the order they were added."""
    rows = connection.query_all("SELECT url FROM entity_links WHERE entity_id = ? ORDER BY rowid", (entity_id,))
    return [row["url"] for row in rows]


def link_count(connection: Connection, entity_id: int) -> int:
    """Return how many URLs an entity links to."""
    row = connection.query_one("SELECT COUNT(*) AS n FROM entity_links WHERE entity_id = ?", (entity_id,))
    assert row is not None
    return int(row["n"])
