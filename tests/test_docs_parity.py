"""The doc tables list every command and setting the code defines."""

import argparse
from pathlib import Path

from mcp_memory.cli import _build_parser
from mcp_memory.config import Settings

_DOCS = Path(__file__).parent.parent / "docs"


def _command_paths(parser: argparse.ArgumentParser, prefix: tuple[str, ...] = ()) -> list[tuple[str, ...]]:
    paths = []
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for name, child in action.choices.items():
                nested = _command_paths(child, (*prefix, name))
                paths += nested or [(*prefix, name)]
    return paths


def test_commands_doc_lists_every_command() -> None:
    doc = (_DOCS / "commands.md").read_text()
    missing = [" ".join(path) for path in _command_paths(_build_parser()) if f"`{' '.join(path)}" not in doc]
    assert not missing


def test_configuration_doc_lists_every_setting() -> None:
    doc = (_DOCS / "configuration.md").read_text()
    missing = [name for name in Settings.model_fields if f"`{name}`" not in doc]
    assert not missing
