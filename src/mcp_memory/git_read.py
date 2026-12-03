"""Read-only git commands that fail soft and never hang."""

from __future__ import annotations

import shutil
import subprocess
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


class GitReader:
    """Run git commands in a directory with one timeout, returning stdout, or "" on any failure.

    Undecodable output is replaced. When strict, undecodable output, a timeout or a failure to
    start git raises instead.
    """

    def __init__(self, timeout: float, *, strict: bool = False) -> None:
        self._git = shutil.which("git")
        self._timeout = timeout
        self._strict = strict

    def __call__(self, directory: Path | str, *args: str, stdin: str | None = None) -> str:
        if self._git is None:
            return ""
        try:
            run = subprocess.run(
                [self._git, *args],
                check=False,
                cwd=directory,
                input=stdin,
                capture_output=True,
                encoding="utf-8",
                errors="strict" if self._strict else "replace",
                timeout=self._timeout,
            )
        except (OSError, subprocess.SubprocessError, UnicodeDecodeError):
            if self._strict:
                raise
            return ""
        return run.stdout if run.returncode == 0 else ""
