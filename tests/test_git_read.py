"""Tests for the soft-failing git reader."""

from __future__ import annotations

import shutil
import subprocess
from typing import TYPE_CHECKING

import pytest

from mcp_memory.git_read import GitReader

if TYPE_CHECKING:
    from pathlib import Path


def _latin1_blob(tmp_path: Path) -> str:
    git = str(shutil.which("git"))
    subprocess.run([git, "-C", str(tmp_path), "init", "-q"], check=True)
    (tmp_path / "file").write_bytes(b"caf\xe9\n")
    command = [git, "-C", str(tmp_path), "hash-object", "-w", "file"]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout.strip()


def test_replaces_undecodable_output(tmp_path: Path) -> None:
    assert GitReader(10)(tmp_path, "cat-file", "blob", _latin1_blob(tmp_path)) == "caf\ufffd\n"


def test_strict_raises_for_undecodable_output(tmp_path: Path) -> None:
    with pytest.raises(UnicodeDecodeError):
        GitReader(10, strict=True)(tmp_path, "cat-file", "blob", _latin1_blob(tmp_path))
