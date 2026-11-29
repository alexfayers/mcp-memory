"""Tests for the shared file lock."""

from __future__ import annotations

from pathlib import Path

import pytest

from mcp_memory.atomic_write import locked


def test_lock_file_is_private_and_a_linked_lock_path_is_refused(tmp_path: Path) -> None:
    lock_path = tmp_path / "state" / "x.lock"
    with locked(lock_path):
        pass
    assert lock_path.stat().st_mode & 0o777 == 0o600

    linked = tmp_path / "linked.lock"
    linked.symlink_to(tmp_path / "target")
    with pytest.raises(OSError, match="symbolic links"), locked(linked):
        pass
    assert not (tmp_path / "target").exists()
