"""The queue of finished conversation turns that the dream distill tier reads."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mcp_memory.storage.connection import Connection


class CaptureRepository:
    """Queues conversation turns for later distillation."""

    def __init__(self, connection: Connection) -> None:
        self._conn = connection

    def enqueue(self, project: str, prompt: str, reply: str) -> bool:
        """Queue a turn, or return False when the same turn is already queued."""
        content_hash = hashlib.sha256(f"{project}\x00{prompt}\x00{reply}".encode()).hexdigest()
        cursor = self._conn.write(
            "INSERT OR IGNORE INTO capture_queue (project, prompt, reply, content_hash) VALUES (?, ?, ?, ?)",
            (project, prompt, reply, content_hash),
        )
        return cursor.rowcount == 1
