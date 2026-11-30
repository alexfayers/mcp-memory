"""Helpers for reading and writing JSONC-like files used by local tool configs."""

from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
from typing import Any

from .atomic_write import write_json_atomic


def _consume_string_char(ch: str, escape: bool) -> tuple[bool, bool]:
    """Return (still_in_string, new_escape) after appending ch inside a string."""
    if escape:
        return True, False
    if ch == "\\":
        return True, True
    return ch != '"', False


def _strip_jsonc_comments(text: str) -> str:
    """Remove // and /* */ comments from JSONC text while preserving strings."""
    out: list[str] = []
    in_string = False
    in_line_comment = False
    in_block_comment = False
    escape = False
    i = 0
    while i < len(text):
        ch = text[i]
        nxt = text[i + 1] if i + 1 < len(text) else ""
        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
                out.append(ch)
            i += 1
            continue
        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue
        if in_string:
            out.append(ch)
            in_string, escape = _consume_string_char(ch, escape)
            i += 1
            continue
        if ch == '"':
            in_string = True
            out.append(ch)
            i += 1
            continue
        if ch == "/" and nxt == "/":
            in_line_comment = True
            i += 2
            continue
        if ch == "/" and nxt == "*":
            in_block_comment = True
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _remove_trailing_commas(text: str) -> str:
    """Remove trailing commas before object/array close tokens."""
    return re.sub(r",\s*([}\]])", r"\1", text)


def load_jsonc_object(path: Path) -> dict[str, object]:
    """Load JSON or JSONC from disk and return a mapping."""
    raw = path.read_text(encoding="utf-8")
    cleaned = _remove_trailing_commas(_strip_jsonc_comments(raw))
    data = json.loads(cleaned)
    if not isinstance(data, dict):
        msg = f"error: {path} must contain a top-level object"
        raise TypeError(msg)
    return data


def read_config(path: Path) -> dict[str, Any]:
    """Read a tool's JSON or JSONC config, or an empty one when the file is missing or empty."""
    return load_jsonc_object(path) if path.exists() and path.stat().st_size > 0 else {}


def write_config(path: Path, config: dict[str, Any]) -> None:
    """Write a tool's config atomically as plain JSON, replacing a symlink's target rather than the link.

    A file that has comments is first copied to ``<name>.bak``, since the rewrite drops them.
    A new file gets the umask's default mode.
    """
    target = path.resolve()
    if target.exists() and _strip_jsonc_comments(raw := target.read_text(encoding="utf-8")) != raw:
        shutil.copy2(target, target.with_name(f"{target.name}.bak"))
    write_json_atomic(target, config, indent=2, private=False)
