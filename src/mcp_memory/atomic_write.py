"""Atomic JSON writes and exclusive file locks, shared by the state and status files."""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import tempfile


def write_json_atomic(path: Path, data: object) -> None:
    """Write ``data`` as JSON to ``path`` atomically (temp file + replace)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    tmp_path = Path(tmp)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle)
        tmp_path.replace(path)
    except OSError:
        tmp_path.unlink()
        raise


@contextmanager
def locked(lock_path: Path) -> Generator[None, None, None]:
    """Hold an exclusive lock on ``lock_path`` across processes, creating it as ``0600`` and never following a link.

    Yields:
        Nothing, while the lock is held.
    """
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with os.fdopen(os.open(lock_path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)) as lock_file:
        fcntl.flock(lock_file, fcntl.LOCK_EX)
        yield
