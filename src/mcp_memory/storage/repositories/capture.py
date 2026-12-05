"""The queue of finished conversation turns that the dream distill tier reads."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mcp_memory.storage.connection import Connection


@dataclass(frozen=True)
class CapturedTurn:
    """A queued conversation turn."""

    id: int
    project: str
    prompt: str
    reply: str


class CaptureRepository:
    """Queues conversation turns for later distillation."""

    def __init__(self, connection: Connection) -> None:
        self._conn = connection

    def enqueue(self, project: str, prompt: str, reply: str) -> bool:
        """Queue a turn, or return False when the same turn is already queued."""
        content_hash = hashlib.sha256(f"{project}\x00{prompt}\x00{reply}".encode()).hexdigest()
        with self._conn.transaction():
            cursor = self._conn.write(
                "INSERT OR IGNORE INTO capture_queue (project, prompt, reply, content_hash) VALUES (?, ?, ?, ?)",
                (project, prompt, reply, content_hash),
            )
        return cursor.rowcount == 1

    def pending(self, limit: int) -> list[CapturedTurn]:
        """Return the oldest queued turns, up to ``limit``."""
        rows = self._conn.query_all(
            "SELECT id, project, prompt, reply FROM capture_queue ORDER BY id LIMIT ?", (limit,)
        )
        return [CapturedTurn(row["id"], row["project"], row["prompt"], row["reply"]) for row in rows]

    def purge(self, ids: list[int]) -> None:
        """Delete the queued turns with these ids."""
        with self._conn.transaction():
            self._conn.write_many("DELETE FROM capture_queue WHERE id = ?", [(turn_id,) for turn_id in ids])
