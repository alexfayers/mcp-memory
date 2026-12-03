"""Cumulative memory-write tracker - nudges a heavy dream once a threshold is reached.

Unlike hooks/tracker.py (which counts tool calls *without* a memory write and blocks
at a low threshold), this is a single global counter of memory *writes* that persists
across sessions and tasks. It is never cleared on task lifecycle events.
"""

from __future__ import annotations

import contextlib
import json
import logging
from pathlib import Path

from mcp_memory.config import OLD_HEAVY_DREAM_STATE, StateFile, get_state_path

logger = logging.getLogger("hooks")

_REVIEW_NUDGE_THRESHOLD = 40
_WRITES_KEY = "writes"


def _state_path() -> Path:
    """Return the path to the state file, renaming the file in place from its old name if only that one exists."""
    old = get_state_path(OLD_HEAVY_DREAM_STATE)
    if old.exists() and not get_state_path(StateFile.HEAVY_DREAM).exists():
        with contextlib.suppress(OSError):
            old.replace(old.with_name(StateFile.HEAVY_DREAM))
    return get_state_path(StateFile.HEAVY_DREAM)


def _read_count() -> int:
    try:
        data = dict(json.loads(_state_path().read_text()))
    except (FileNotFoundError, json.JSONDecodeError, TypeError, ValueError):
        return 0
    count = data.get(_WRITES_KEY, 0)
    return count if isinstance(count, int) else 0


def _write_count(count: int) -> None:
    _state_path().parent.mkdir(parents=True, exist_ok=True)
    _state_path().write_text(json.dumps({_WRITES_KEY: count}))


def record_write() -> int:
    """Increment the cumulative memory-write counter and return the new value."""
    count = _read_count() + 1
    _write_count(count)
    return count


def should_nudge(threshold: int = _REVIEW_NUDGE_THRESHOLD) -> bool:
    """Return True if the cumulative write count has reached the nudge threshold."""
    return _read_count() >= threshold


def reset() -> None:
    """Reset the cumulative memory-write counter to zero."""
    _write_count(0)
