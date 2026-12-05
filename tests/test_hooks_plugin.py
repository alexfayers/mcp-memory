"""Tests for the memory hooks plugin."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from contextlib import AbstractContextManager
from dataclasses import replace
from datetime import UTC, datetime
import json
from pathlib import Path
import shutil
import socket
import subprocess
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest

pytest.importorskip("cline_hooks")

from cline_hooks.core.plugin import HooksPlugin, collect_hook_results, hookimpl, load_plugins, plugins_override
from cline_hooks.core.state import set_hook_context
from cline_hooks.core.vocabulary import BOOKKEEPING_TOOLS, FILE_EDIT_TOOLS, MESSAGE_TOOLS, SKILL_TOOLS
from cline_hooks.frontends.antigravity.protocol import AntigravityProtocol
from cline_hooks.frontends.claude_code.protocol import ClaudeCodeProtocol
from cline_hooks.plugins.startup_blocks import RESERVE_CHARS, StartupBlocksPlugin

from mcp_memory import api_client, nudge_count, server
from mcp_memory.api import _recent_memory, _safe_project
from mcp_memory.config import DREAM_SESSION_ENV
from mcp_memory.hooks.plugin import (
    _EDIT_TOOL_WEIGHT,
    _FRUSTRATION_NUDGE_TEMPLATE,
    _REDUNDANT_LABEL_WARNING,
    ENABLE_FRUSTRATION_CHECK,
    ENABLE_PROFANITY_CHECK,
    MemoryPlugin,
    _build_task_start_context,
    _find_project_from_path,
    _frustration_tier,
    _has_repeated_punct,
    _is_caps_shouting,
    _is_file_edit,
    _is_memory_read,
    _is_memory_server_reachable,
    _is_memory_write,
    _parse_mcp_arguments,
    _resolve_anchor,
    _resolved_project_set,
    _workspace_entity_note,
    resolve_project_for_path,
)
from mcp_memory.hooks.recall import surface
from mcp_memory.hooks.tracker import _MEMORY_BLOCK_THRESHOLD, _MEMORY_WARN_RATIO, get_scope, set_scope
from mcp_memory.models import Relation
from mcp_memory.path_resolver import normalize_path
from mcp_memory.storage import open_writable
from mcp_memory.tool_names import READ_ONLY_TOOLS

if TYPE_CHECKING:
    from collections.abc import Callable

    from cline_hooks.core.plugin import HookResult

    from mcp_memory.storage import Storage
    from tests.conftest import FakeApi

_needs_profanity_check = pytest.mark.skipif(
    not ENABLE_PROFANITY_CHECK,
    reason="profanity detection is gated off by plugin.ENABLE_PROFANITY_CHECK",
)

_needs_frustration_check = pytest.mark.skipif(
    not ENABLE_FRUSTRATION_CHECK,
    reason="frustration nudge is gated off by plugin.ENABLE_FRUSTRATION_CHECK",
)

_READ_TOOL_NAMES = sorted(READ_ONLY_TOOLS)

_REGISTERED_READ_ONLY = {tool.name: tool.annotations.read_only_hint for tool in asyncio.run(server.mcp.list_tools())}

_EDIT_TOOL_NAMES = sorted(FILE_EDIT_TOOLS)

_FRUSTRATION_MARKER = _FRUSTRATION_NUDGE_TEMPLATE.split(" [", 1)[0]


class TestFindProjectFromPath:
    def test_finds_git_repo_from_file(self, tmp_path: Path) -> None:
        repo = tmp_path / "my-project"
        (repo / ".git").mkdir(parents=True)
        (repo / "src").mkdir()
        assert _find_project_from_path(str(repo / "src" / "foo.py")) == "my-project"

    def test_finds_git_repo_from_directory(self, tmp_path: Path) -> None:
        repo = tmp_path / "my-project"
        (repo / ".git").mkdir(parents=True)
        (repo / "src").mkdir()
        assert _find_project_from_path(str(repo / "src")) == "my-project"

    def test_finds_git_repo_at_root(self, tmp_path: Path) -> None:
        repo = tmp_path / "my-project"
        (repo / ".git").mkdir(parents=True)
        assert _find_project_from_path(str(repo)) == "my-project"

    def test_returns_none_when_no_git(self, tmp_path: Path) -> None:
        no_repo = tmp_path / "plain-dir"
        no_repo.mkdir()
        assert _find_project_from_path(str(no_repo)) is None

    def test_returns_none_for_nonexistent_path(self, tmp_path: Path) -> None:
        assert _find_project_from_path(str(tmp_path / "nonexistent" / "file.py")) is None

    def test_finds_nearest_git_repo(self, tmp_path: Path) -> None:
        outer = tmp_path / "outer"
        inner = outer / "inner"
        (outer / ".git").mkdir(parents=True)
        (inner / ".git").mkdir(parents=True)
        assert _find_project_from_path(str(inner / "file.py")) == "inner"


class TestResolveAnchor:
    def test_returns_git_root_when_no_marker_configured(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("MCP_MEMORY_WORKSPACE_MARKERS", raising=False)
        pkg = tmp_path / "workspace" / "src" / "PkgA"
        (pkg / ".git").mkdir(parents=True)
        assert _resolve_anchor(str(pkg / "lib" / "x.py")) == (pkg.resolve(), "PkgA")

    def test_collapses_to_workspace_root_when_marker_found(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("MCP_MEMORY_WORKSPACE_MARKERS", ".marker")
        workspace = tmp_path / "workspace"
        (workspace / ".marker").mkdir(parents=True)
        pkg = workspace / "src" / "PkgA"
        (pkg / ".git").mkdir(parents=True)
        assert _resolve_anchor(str(pkg / "lib" / "x.py")) == (workspace.resolve(), "PkgA")

    def test_returns_none_when_no_git_root(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("MCP_MEMORY_WORKSPACE_MARKERS", raising=False)
        plain = tmp_path / "plain"
        plain.mkdir()
        assert _resolve_anchor(str(plain)) is None


def _marker_contributor(markers: frozenset[str]) -> HooksPlugin:
    class MarkerContributor(HooksPlugin):
        @hookimpl
        def memory_workspace_markers(self) -> frozenset[str]:
            return markers

    return MarkerContributor()


def _workspace_with_package(tmp_path: Path, *markers: str) -> tuple[Path, Path]:
    workspace = tmp_path / "workspace"
    for marker in markers:
        (workspace / marker).mkdir(parents=True)
    pkg = workspace / "src" / "PkgA"
    (pkg / ".git").mkdir(parents=True)
    return workspace.resolve(), pkg


class TestContributedWorkspaceMarkers:
    @pytest.mark.parametrize("marker", [".marker", ".workspace-root"])
    def test_env_var_and_contributed_markers_both_anchor(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, marker: str
    ) -> None:
        monkeypatch.setenv("MCP_MEMORY_WORKSPACE_MARKERS", ".marker")
        workspace, pkg = _workspace_with_package(tmp_path, marker)
        with plugins_override([_real_plugin(), _marker_contributor(frozenset({".workspace-root"}))]):
            assert _resolve_anchor(str(pkg / "lib" / "x.py")) == (workspace, "PkgA")


class TestSafeProject:
    def test_reuses_project_already_mapped_under_anchor(self, tmp_path: Path) -> None:
        db = open_writable(tmp_path / "memory.db")
        workspace = tmp_path / "workspace"
        (workspace / "src" / "PkgA").mkdir(parents=True)
        db.projects.set_paths("platform", [str(workspace)])
        assert _safe_project(workspace, "PkgA", db) == "platform"

    def test_pins_to_existing_project_matching_basename(self, tmp_path: Path) -> None:
        db = open_writable(tmp_path / "memory.db")
        db.entities.create("PkgA", [{"name": "task/x", "entityType": "task", "observations": ["o"]}])
        anchor = tmp_path / "PkgA"
        anchor.mkdir()
        assert _safe_project(anchor, "PkgA", db) == "PkgA"

    def test_reuses_project_already_mapped_below_anchor(self, tmp_path: Path) -> None:
        db = open_writable(tmp_path / "memory.db")
        workspace = tmp_path / "workspace"
        (workspace / "src" / "PkgA").mkdir(parents=True)
        db.projects.set_paths("platform", [str(workspace / "src" / "PkgA")])
        assert _safe_project(workspace, "workspace", db) == "platform"

    def test_returns_none_when_name_is_unknown(self, tmp_path: Path) -> None:
        db = open_writable(tmp_path / "memory.db")
        anchor = tmp_path / "BrandNew"
        anchor.mkdir()
        assert _safe_project(anchor, "BrandNew", db) is None


@pytest.fixture(autouse=True)
def _isolate_plugins() -> Iterator[None]:
    """Keep every test off real plugin entry-point discovery."""
    with plugins_override([]):
        yield


@pytest.fixture(autouse=True)
def _isolate_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Point every test at a throwaway database so none touches the real user memory DB."""
    monkeypatch.setenv("MCP_MEMORY_DB_PATH", str(tmp_path / "hooks-test.db"))


def _real_plugin() -> MemoryPlugin:
    """A MemoryPlugin with only the tracker side-effects patched (auto-register left live)."""
    with (
        patch("mcp_memory.hooks.plugin.clear"),
        patch("mcp_memory.hooks.plugin.reset"),
    ):
        return MemoryPlugin()


class TestAutoRegister:
    def _task_start(self, workspace: Path) -> HookResult | None:
        return _real_plugin().on_hook("TaskStart", task_id="t1", workspace_roots=[str(workspace)])

    def test_registers_the_repo_root_under_the_project_the_server_names(self, tmp_path: Path, api: FakeApi) -> None:
        repo = tmp_path / "acme"
        (repo / ".git").mkdir(parents=True)
        api.results.update({"project-paths": {}, "register-workspace": "platform"})
        result = self._task_start(repo)
        assert ("register-workspace", {"anchor": str(repo), "basename": "acme"}) in api.calls
        assert result is not None
        assert any("platform" in note for note in result.notes)

    def test_note_but_no_mint_when_unknown(self, tmp_path: Path, api: FakeApi) -> None:
        repo = tmp_path / "weird"
        (repo / ".git").mkdir(parents=True)
        api.results.update({"project-paths": {}, "register-workspace": None})
        result = self._task_start(repo)
        assert result is not None
        assert any("set_metadata" in note and "add=" in note for note in result.notes)

    def test_no_register_when_already_mapped(self, tmp_path: Path, api: FakeApi) -> None:
        repo = tmp_path / "repo"
        (repo / ".git").mkdir(parents=True)
        api.results["project-paths"] = {"platform": [normalize_path(str(repo))]}
        self._task_start(repo)
        assert "register-workspace" not in [op for op, _ in api.calls]

    def test_home_anchor_is_never_registered(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, api: FakeApi
    ) -> None:
        home = tmp_path / "home"
        (home / ".git").mkdir(parents=True)
        monkeypatch.setattr(Path, "home", lambda: home)
        api.results["project-paths"] = {}
        self._task_start(home)
        assert "register-workspace" not in [op for op, _ in api.calls]

    def test_collapses_to_workspace_marker_root(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, api: FakeApi
    ) -> None:
        monkeypatch.setenv("MCP_MEMORY_WORKSPACE_MARKERS", ".marker")
        workspace = tmp_path / "workspace"
        (workspace / ".marker").mkdir(parents=True)
        pkg = workspace / "src" / "PkgA"
        (pkg / ".git").mkdir(parents=True)
        api.results.update({"project-paths": {}, "register-workspace": "PkgA"})
        self._task_start(pkg)
        assert ("register-workspace", {"anchor": str(workspace), "basename": "PkgA"}) in api.calls

    def test_server_error_does_not_break_task_start(self, tmp_path: Path) -> None:
        repo = tmp_path / "acme"
        (repo / ".git").mkdir(parents=True)
        assert self._task_start(repo) is not None


@pytest.fixture
def plugin() -> Iterator[MemoryPlugin]:
    """Create a fresh MemoryPlugin with tracker functions mocked out."""
    blocked_projects: set[str] = set()

    def _has_blocked(_task_id: str, project: str) -> bool:
        return project in blocked_projects

    def _mark_blocked(_task_id: str, project: str) -> None:
        blocked_projects.add(project)

    with (
        patch("mcp_memory.hooks.plugin.clear"),
        patch("mcp_memory.hooks.plugin.increment"),
        patch("mcp_memory.hooks.plugin.reset"),
        patch("mcp_memory.hooks.plugin.has_scope_blocked", side_effect=_has_blocked),
        patch("mcp_memory.hooks.plugin.mark_scope_blocked", side_effect=_mark_blocked),
        patch("mcp_memory.hooks.plugin.resolve_project_for_path", return_value=None),
        patch.object(MemoryPlugin, "_maybe_auto_register", return_value=None),
    ):
        yield MemoryPlugin()


@pytest.fixture
def live_plugin() -> Iterator[MemoryPlugin]:
    """A MemoryPlugin on the real tracker with a started task and a reachable memory server."""
    with (
        patch.object(MemoryPlugin, "_maybe_auto_register", return_value=None),
        patch("mcp_memory.hooks.plugin._is_memory_server_reachable", return_value=True),
    ):
        plugin = MemoryPlugin()
        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[])
        yield plugin


def _registered_paths(mapping: dict[Path, str]) -> AbstractContextManager[object]:
    return patch(
        "mcp_memory.hooks.plugin.resolve_project_for_path",
        side_effect=lambda path: next(
            (name for root, name in mapping.items() if Path(path).is_relative_to(root)), None
        ),
    )


class TestMemoryPluginScopeTracking:
    def test_initial_scope_is_unknown(self, plugin: MemoryPlugin) -> None:
        assert get_scope("t1") is None

    def test_task_start_sets_scope_from_git_repo(self, plugin: MemoryPlugin, tmp_path: Path) -> None:
        repo = tmp_path / "test-repo"
        (repo / ".git").mkdir(parents=True)
        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(repo)])
        assert get_scope("t1") == "test-repo"

    def test_task_start_falls_back_to_dir_name(self, plugin: MemoryPlugin, tmp_path: Path) -> None:
        no_repo = tmp_path / "plain-workspace"
        no_repo.mkdir()
        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(no_repo)])
        assert get_scope("t1") == "plain-workspace"

    def test_post_tool_use_updates_scope_from_file_path(self, plugin: MemoryPlugin, tmp_path: Path) -> None:
        repo_a = tmp_path / "repo-a"
        repo_b = tmp_path / "repo-b"
        (repo_a / ".git").mkdir(parents=True)
        (repo_b / ".git").mkdir(parents=True)

        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(repo_a)])
        assert get_scope("t1") == "repo-a"

        with _registered_paths({repo_b: "repo-b"}):
            plugin.on_hook(
                "PostToolUse",
                task_id="t1",
                tool_name="write_to_file",
                parameters={"path": str(repo_b / "src" / "file.py")},
            )
        assert get_scope("t1") == "repo-b"

    def test_post_tool_use_updates_scope_from_read_path(self, plugin: MemoryPlugin, tmp_path: Path) -> None:
        repo_a = tmp_path / "repo-a"
        repo_b = tmp_path / "repo-b"
        (repo_a / ".git").mkdir(parents=True)
        (repo_b / ".git").mkdir(parents=True)

        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(repo_a)])
        with _registered_paths({repo_b: "repo-b"}):
            plugin.on_hook(
                "PostToolUse",
                task_id="t1",
                tool_name="read_file",
                parameters={"path": str(repo_b / "src" / "file.py")},
            )
        assert get_scope("t1") == "repo-b"

    def test_post_tool_use_updates_scope_from_working_dir(self, plugin: MemoryPlugin, tmp_path: Path) -> None:
        repo = tmp_path / "my-repo"
        (repo / ".git").mkdir(parents=True)

        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(tmp_path)])
        with _registered_paths({repo: "my-repo"}):
            plugin.on_hook(
                "PostToolUse",
                task_id="t1",
                tool_name="execute_command",
                parameters={"working_dir": str(repo)},
            )
        assert get_scope("t1") == "my-repo"

    def test_scope_preserved_when_unregistered_repo_entered(self, plugin: MemoryPlugin, tmp_path: Path) -> None:
        repo = tmp_path / "my-repo"
        other = tmp_path / "other-repo"
        (repo / ".git").mkdir(parents=True)
        (other / ".git").mkdir(parents=True)

        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(repo)])
        plugin.on_hook(
            "PostToolUse",
            task_id="t1",
            tool_name="execute_command",
            parameters={"working_dir": str(other)},
        )
        assert get_scope("t1") == "my-repo"

    def test_scope_preserved_when_no_git_found(self, plugin: MemoryPlugin, tmp_path: Path) -> None:
        repo = tmp_path / "my-repo"
        (repo / ".git").mkdir(parents=True)
        no_git = tmp_path / "no-git"
        no_git.mkdir()

        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(repo)])
        plugin.on_hook(
            "PostToolUse",
            task_id="t1",
            tool_name="execute_command",
            parameters={"working_dir": str(no_git)},
        )
        assert get_scope("t1") == "my-repo"

    def test_task_start_under_home_repo_falls_back_to_dir_name(
        self, plugin: MemoryPlugin, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        home = tmp_path / "home"
        (home / ".git").mkdir(parents=True)
        (home / "sub").mkdir()
        monkeypatch.setattr(Path, "home", lambda: home)

        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(home / "sub")])
        assert get_scope("t1") == "sub"


class TestSessionScopeIsolation:
    def test_scope_isolated_between_sessions(self, plugin: MemoryPlugin, tmp_path: Path) -> None:
        repo_a = tmp_path / "repo-a"
        repo_b = tmp_path / "repo-b"
        (repo_a / ".git").mkdir(parents=True)
        (repo_b / ".git").mkdir(parents=True)
        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(repo_a)])
        plugin.on_hook("TaskStart", task_id="t2", workspace_roots=[str(repo_b)])

        result = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="use_mcp_tool",
            parameters={
                "tool_name": "create_entities",
                "arguments": '{"project": "repo-a"}',
            },
        )
        assert result is None

    def test_file_path_scope_does_not_leak_to_other_session(self, plugin: MemoryPlugin, tmp_path: Path) -> None:
        repo_a = tmp_path / "repo-a"
        repo_b = tmp_path / "repo-b"
        (repo_a / ".git").mkdir(parents=True)
        (repo_b / ".git").mkdir(parents=True)
        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(repo_a)])
        plugin.on_hook("TaskStart", task_id="t2", workspace_roots=[str(repo_a)])
        plugin.on_hook(
            "PostToolUse",
            task_id="t1",
            tool_name="replace_in_file",
            parameters={"path": str(repo_b / "src" / "file.py")},
        )

        result = plugin.on_hook(
            "PreToolUse",
            task_id="t2",
            tool_name="use_mcp_tool",
            parameters={
                "tool_name": "create_entities",
                "arguments": '{"project": "repo-a"}',
            },
        )
        assert result is None

    def test_scope_survives_new_plugin_instance(self, plugin: MemoryPlugin, tmp_path: Path) -> None:
        repo_a = tmp_path / "repo-a"
        (repo_a / ".git").mkdir(parents=True)
        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(repo_a)])

        result = MemoryPlugin().on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="use_mcp_tool",
            parameters={
                "tool_name": "create_entities",
                "arguments": '{"project": "other"}',
            },
        )
        assert result is not None
        assert result.block is not None
        assert "`repo-a`" in result.block

    def test_pre_mcp_uses_session_scope_without_workspace_roots(self, plugin: MemoryPlugin, tmp_path: Path) -> None:
        repo_a = tmp_path / "repo-a"
        (repo_a / ".git").mkdir(parents=True)
        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(repo_a)])

        result = plugin.on_hook(
            "PreMcpToolUse",
            task_id="t1",
            mcp_tool_name="create_entities",
            mcp_arguments='{"project": "other"}',
        )
        assert result is not None
        assert result.block is not None
        assert "`repo-a`" in result.block


class TestMemoryPluginMessages:
    def test_block_message_includes_project_scope(self, plugin: MemoryPlugin, tmp_path: Path) -> None:
        repo = tmp_path / "my-project"
        (repo / ".git").mkdir(parents=True)
        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(repo)])

        with (
            patch("mcp_memory.hooks.plugin.should_block", return_value=True),
            patch("mcp_memory.hooks.plugin._is_memory_server_reachable", return_value=True),
        ):
            result = plugin.on_hook(
                "PreToolUse",
                task_id="t1",
                tool_name="execute_command",
                parameters={},
            )
        assert result is not None
        assert result.block is not None
        assert "`my-project`" in result.block

    def test_reminder_message_includes_project_scope(self, plugin: MemoryPlugin, tmp_path: Path) -> None:
        repo = tmp_path / "cool-project"
        (repo / ".git").mkdir(parents=True)
        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(repo)])

        with patch("mcp_memory.hooks.plugin.should_warn", return_value=True):
            result = plugin.on_hook(
                "PostToolUse",
                task_id="t1",
                tool_name="write_to_file",
                parameters={"path": str(repo / "file.py")},
            )
        assert result is not None
        assert len(result.notes) == 1
        assert "`cool-project`" in result.notes[0]

    def test_reminder_comes_only_at_the_soft_threshold(self, live_plugin: MemoryPlugin) -> None:
        live_plugin.on_hook("PostToolUse", task_id="t1", tool_name="replace_in_file", parameters={})
        for _ in range(int(_MEMORY_BLOCK_THRESHOLD * _MEMORY_WARN_RATIO) - 1):
            assert live_plugin.on_hook("PostToolUse", task_id="t1", tool_name="execute_command", parameters={}) is None
        reminded = live_plugin.on_hook("PostToolUse", task_id="t1", tool_name="execute_command", parameters={})
        assert reminded is not None
        assert "MEMORY CHECK" in reminded.notes[0]

    def test_each_reminder_and_nudge_shown_is_counted(self, plugin: MemoryPlugin, tmp_path: Path) -> None:
        repo = tmp_path / "cool-project"
        (repo / ".git").mkdir(parents=True)
        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(repo)])
        with patch("mcp_memory.hooks.plugin.should_warn", return_value=True):
            plugin.on_hook(
                "PostToolUse",
                task_id="t1",
                tool_name="write_to_file",
                parameters={"path": str(repo / "file.py")},
            )
        assert nudge_count.read() == {"reminder": 1}

        plugin.on_hook("AttemptCompletion", task_id="t1")
        plugin.on_hook("PreCompact", task_id="t1")
        with (
            patch("mcp_memory.hooks.plugin.should_nudge", return_value=True),
            patch("mcp_memory.hooks.plugin._is_memory_server_reachable", return_value=False),
            patch("mcp_memory.hooks.plugin.reset_review"),
        ):
            plugin.on_hook("UserPromptSubmit", task_id="t1")

        assert nudge_count.read() == {"reminder": 1, "completion": 1, "compact": 1, "review": 1}

    def test_a_turn_with_no_reminder_is_not_counted(self, plugin: MemoryPlugin) -> None:
        plugin.on_hook("UserPromptSubmit", task_id="t1", message="hello")

        assert nudge_count.read() == {}

    def test_reminder_and_block_tell_the_model_to_edit_a_replaced_observation(self, plugin: MemoryPlugin) -> None:
        with (
            patch("mcp_memory.hooks.plugin.should_block", return_value=True),
            patch("mcp_memory.hooks.plugin.should_warn", return_value=True),
            patch("mcp_memory.hooks.plugin._is_memory_server_reachable", return_value=True),
        ):
            blocked = plugin.on_hook("PreToolUse", task_id="t1", tool_name="execute_command", parameters={})
            reminded = plugin.on_hook("PostToolUse", task_id="t1", tool_name="execute_command", parameters={})
        assert blocked is not None
        assert reminded is not None
        assert "edit_observation" in (blocked.block or "")
        assert "edit_observation" in reminded.notes[0]

    def test_reminder_and_completion_ask_for_lasting_facts_only(self, plugin: MemoryPlugin) -> None:
        with (
            patch("mcp_memory.hooks.plugin.should_warn", return_value=True),
            patch("mcp_memory.hooks.plugin._is_memory_server_reachable", return_value=True),
        ):
            reminded = plugin.on_hook("PostToolUse", task_id="t1", tool_name="execute_command", parameters={})
        completed = plugin.on_hook("AttemptCompletion", task_id="t1")
        assert reminded is not None
        assert completed is not None
        assert "MUST NOT narrate implementation steps" in reminded.notes[0]
        assert "MUST NOT narrate implementation steps" in completed.notes[0]

    @pytest.mark.parametrize("warn", [False, True])
    def test_reminder_fires_for_any_tool_type_once_the_soft_threshold_is_reached(
        self, plugin: MemoryPlugin, warn: bool
    ) -> None:
        with patch("mcp_memory.hooks.plugin.should_warn", return_value=warn):
            result = plugin.on_hook("PostToolUse", task_id="t1", tool_name="web_fetch", parameters={})
        assert (result is not None) is warn


class TestMemoryPluginServerDownGating:
    def test_blocks_when_server_reachable_and_over_threshold(self, plugin: MemoryPlugin) -> None:
        with (
            patch("mcp_memory.hooks.plugin.should_block", return_value=True),
            patch("mcp_memory.hooks.plugin._is_memory_server_reachable", return_value=True),
        ):
            result = plugin.on_hook(
                "PreToolUse",
                task_id="t1",
                tool_name="execute_command",
                parameters={},
            )
        assert result is not None
        assert result.block is not None

    def test_does_not_block_when_server_unreachable(self, plugin: MemoryPlugin) -> None:
        with (
            patch("mcp_memory.hooks.plugin.should_block", return_value=True),
            patch("mcp_memory.hooks.plugin._is_memory_server_reachable", return_value=False),
        ):
            result = plugin.on_hook(
                "PreToolUse",
                task_id="t1",
                tool_name="execute_command",
                parameters={},
            )
        assert result is not None
        assert result.block is None
        assert len(result.notes) == 1
        assert "unavailable" in result.notes[0].lower()

    def test_no_reachability_check_when_below_threshold(self, plugin: MemoryPlugin) -> None:
        with (
            patch("mcp_memory.hooks.plugin.should_block", return_value=False),
            patch("mcp_memory.hooks.plugin._is_memory_server_reachable") as mock_reachable,
        ):
            result = plugin.on_hook(
                "PreToolUse",
                task_id="t1",
                tool_name="execute_command",
                parameters={},
            )
        assert result is None
        mock_reachable.assert_not_called()


class TestForeignPathNote:
    def _pre(self, plugin: MemoryPlugin, path: Path) -> HookResult | None:
        return plugin.on_hook("PreToolUse", task_id="t1", tool_name="read_file", parameters={"path": str(path)})

    def test_notes_registered_project_of_other_path_once(self, plugin: MemoryPlugin, tmp_path: Path) -> None:
        repo_a, repo_b = tmp_path / "repo-a", tmp_path / "repo-b"
        set_scope("t1", "repo-a")
        with _registered_paths({repo_a: "repo-a", repo_b: "repo-b"}):
            first = self._pre(plugin, repo_b / "f.py")
            second = self._pre(plugin, repo_b / "g.py")
        assert first is not None
        assert any("repo-b" in note for note in first.notes)
        assert second is None

    def test_notes_path_of_a_prefixed_edit_tool(self, plugin: MemoryPlugin, tmp_path: Path) -> None:
        repo_a, repo_b = tmp_path / "repo-a", tmp_path / "repo-b"
        set_scope("t1", "repo-a")
        with _registered_paths({repo_a: "repo-a", repo_b: "repo-b"}):
            result = plugin.on_hook(
                "PreToolUse",
                task_id="t1",
                tool_name="mcp__srv__write_to_file",
                parameters={"path": str(repo_b / "f.py")},
            )
        assert result is not None
        assert any("repo-b" in note for note in result.notes)

    def test_silent_for_current_and_unregistered_paths(self, plugin: MemoryPlugin, tmp_path: Path) -> None:
        repo_a = tmp_path / "repo-a"
        set_scope("t1", "repo-a")
        with _registered_paths({repo_a: "repo-a"}):
            assert self._pre(plugin, repo_a / "f.py") is None
            assert self._pre(plugin, tmp_path / "other" / "f.py") is None


class TestRegisteredPathResolution:
    def test_task_start_prefers_registered_project(self, plugin: MemoryPlugin, tmp_path: Path) -> None:
        repo = tmp_path / "acme-service-infra"
        (repo / ".git").mkdir(parents=True)
        with patch("mcp_memory.hooks.plugin.resolve_project_for_path", return_value="platform"):
            plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(repo)])
        assert get_scope("t1") == "platform"

    def test_update_from_parameters_uses_resolver(self, plugin: MemoryPlugin, tmp_path: Path) -> None:
        repo = tmp_path / "acme-service-infra"
        (repo / ".git").mkdir(parents=True)
        with patch("mcp_memory.hooks.plugin.resolve_project_for_path", return_value="platform"):
            plugin.on_hook(
                "PostToolUse",
                task_id="t1",
                tool_name="write_to_file",
                parameters={"path": str(repo / "lib" / "x.ts")},
            )
        assert get_scope("t1") == "platform"

    def test_entity_note_signals_override_when_resolved_differs(self, tmp_path: Path) -> None:
        repo = tmp_path / "acme-service-infra"
        repo.mkdir()
        with patch("mcp_memory.hooks.plugin.resolve_project_for_path", return_value="platform"):
            note = _workspace_entity_note([str(repo)])
        assert note is not None
        assert "`project/platform`" in note
        assert "acme-service-infra" in note

    def test_entity_note_no_override_when_resolved_matches_basename(self, tmp_path: Path) -> None:
        repo = tmp_path / "myrepo"
        repo.mkdir()
        with patch("mcp_memory.hooks.plugin.resolve_project_for_path", return_value="myrepo"):
            note = _workspace_entity_note([str(repo)])
        assert note == "The project memory entity for this workspace is `project/myrepo`."


class TestResolveProjectForPath:
    def test_matches_registered_paths_from_the_server(self, tmp_path: Path, api: FakeApi) -> None:
        repo = tmp_path / "acme-service-infra"
        api.results["project-paths"] = {"platform": [normalize_path(str(repo))]}
        assert resolve_project_for_path(str(repo / "lib" / "stack.ts")) == "platform"
        assert resolve_project_for_path(str(tmp_path / "elsewhere")) is None

    def test_server_error_returns_none(self) -> None:
        assert resolve_project_for_path("/anything") is None


class TestResolvedProjectSet:
    def test_empty_workspace_roots_returns_global_only(self) -> None:
        assert _resolved_project_set([]) == ["global"]

    def test_group_siblings_follow_global_and_repo(self, tmp_path: Path, api: FakeApi) -> None:
        api.results["group-members"] = ["cline-hooks", "other"]
        repo = tmp_path / "llm-prompts"
        repo.mkdir()
        assert _resolved_project_set([str(repo)]) == ["global", "llm-prompts", "cline-hooks", "other"]
        assert ("group-members", {"project": "llm-prompts"}) in api.calls

    def test_server_error_falls_back_to_global_and_repo(self, tmp_path: Path) -> None:
        repo = tmp_path / "acme"
        repo.mkdir()
        assert _resolved_project_set([str(repo)]) == ["global", "acme"]


def _task_start_notes(*plugins: HooksPlugin, roots: list[str], **kwargs: object) -> list[str]:
    with (
        plugins_override([_real_plugin(), *plugins]),
        patch("cline_hooks.core.protocol._active_protocol", ClaudeCodeProtocol()),
    ):
        return collect_hook_results(load_plugins(), "TaskStart", task_id="t1", workspace_roots=roots, **kwargs).notes


class TestRecentMemoryStartupBlock:
    @pytest.fixture(autouse=True)
    def _serve_recent_memory(self, api: FakeApi, store: Storage) -> None:
        api.results["recent-memory"] = lambda args: _recent_memory(store, args["project"], args["left"])

    def test_names_the_scope_of_a_relation_into_another_project(self, store: Storage) -> None:
        store.entities.create("acme", [{"name": "project/acme", "entityType": "project", "observations": ["a"]}])
        store.entities.create("global", [{"name": "pattern/p", "entityType": "pattern", "observations": ["b"]}])
        store.relations.create("global", [Relation("pattern/p", "project/acme", "used-in", target_project="acme")])
        assert "global:pattern/p -used-in-> project/acme" in _recent_memory(store, "acme", None)

    def test_lists_recent_entities_of_global_and_repo(self, tmp_path: Path, store: Storage) -> None:
        db = store
        db.entities.create("global", [{"name": "p/one", "entityType": "pattern", "observations": ["first fact"]}])
        db.entities.create("acme", [{"name": "task/two", "entityType": "task", "observations": ["second fact"]}])
        notes = _task_start_notes(StartupBlocksPlugin(), roots=[str(tmp_path / "acme")])
        assert any("- p/one (pattern): first fact\n\n## acme\n- task/two (task): second" in n for n in notes)

    @pytest.mark.parametrize("predecessor_status", ["resolved", "archived"])
    def test_next_section_lists_only_the_link_without_an_open_predecessor(
        self, tmp_path: Path, store: Storage, predecessor_status: str
    ) -> None:
        names = ["task/one", "task/two", "task/three"]
        store.entities.create(
            "acme", [{"name": n, "entityType": "task", "observations": ["x"], "status": "planned"} for n in names]
        )
        store.relations.create(
            "acme",
            [
                Relation(source="task/two", target="task/one", relation_type="depends-on"),
                Relation(source="task/three", target="task/two", relation_type="depends-on"),
            ],
        )
        store.entities.set_status("acme", "task/one", predecessor_status)
        notes = _task_start_notes(StartupBlocksPlugin(), roots=[str(tmp_path / "acme")])
        (note,) = (n for n in notes if n.startswith("Startup block"))
        assert note.split("## next\n")[1].strip().splitlines() == ["- task/two (task, planned): x"]

    def test_budget_keeps_names(self, tmp_path: Path, store: Storage) -> None:
        names = [f"task/{number}" for number in range(5)]
        entities = [{"name": name, "entityType": "task", "observations": ["x" * 70]} for name in names]
        store.entities.create("acme", entities)
        spec = replace(ClaudeCodeProtocol.frontend_spec, max_context_chars=RESERVE_CHARS + 400)
        with patch.object(ClaudeCodeProtocol, "frontend_spec", spec):
            notes = _task_start_notes(StartupBlocksPlugin(), roots=[str(tmp_path / "acme")])
        (note,) = (n for n in notes if n.startswith("Startup block"))
        assert all(f"- {name} (task)" in note for name in names)
        assert note.count("x" * 70) < len(names)

    def test_no_workspace_gives_no_block(self) -> None:
        assert not any(note.startswith("Startup block") for note in _task_start_notes(StartupBlocksPlugin(), roots=[]))


class TestBuildTaskStartContext:
    def test_includes_workspace_entity_note(self, tmp_path: Path) -> None:
        repo = tmp_path / "acme"
        repo.mkdir()
        parts = _build_task_start_context([str(repo)])
        assert any("project/acme" in part for part in parts)

    def test_points_to_the_memory_rule_start_section(self, tmp_path: Path) -> None:
        repo = tmp_path / "acme"
        repo.mkdir()
        parts = _build_task_start_context([str(repo)])
        instructions = next(part for part in parts if "Session-start guidance" in part)
        assert "memory rule's Start section" in instructions

    def test_task_scan_is_conditional_on_outstanding_work_ask(self, tmp_path: Path) -> None:
        repo = tmp_path / "acme"
        repo.mkdir()
        parts = _build_task_start_context([str(repo)])
        instructions = next(part for part in parts if "Session-start guidance" in part)
        assert "only if the opening message asks about outstanding work" in instructions
        assert "only if the user explicitly asks for the full picture" in instructions

    def test_project_list_reflects_resolved_scopes(self, tmp_path: Path, api: FakeApi) -> None:
        api.results["group-members"] = ["cline-hooks"]
        repo = tmp_path / "llm-prompts"
        repo.mkdir()
        parts = _build_task_start_context([str(repo)])
        instructions = next(part for part in parts if "Session-start guidance" in part)
        assert "`global`, `llm-prompts`, `cline-hooks`" in instructions
        assert "projects=['global', 'llm-prompts', 'cline-hooks'])`" in instructions


class TestIsMemoryServerReachable:
    def test_true_when_listening(self, monkeypatch: pytest.MonkeyPatch) -> None:
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        port = listener.getsockname()[1]
        monkeypatch.setenv("MCP_MEMORY_URL", f"http://127.0.0.1:{port}/mcp")
        try:
            assert _is_memory_server_reachable() is True
        finally:
            listener.close()

    def test_false_when_nothing_listening(self, monkeypatch: pytest.MonkeyPatch) -> None:
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        listener.close()
        monkeypatch.setenv("MCP_MEMORY_URL", f"http://127.0.0.1:{port}/mcp")
        assert _is_memory_server_reachable() is False


class TestParseMcpArguments:
    def test_parses_json_string_arguments(self) -> None:
        params: dict[str, object] = {
            "tool_name": "add_observations",
            "arguments": '{"project": "my-proj", "entityName": "foo"}',
        }
        result = _parse_mcp_arguments("use_mcp_tool", params)
        assert result["project"] == "my-proj"

    def test_parses_dict_arguments(self) -> None:
        params: dict[str, object] = {
            "tool_name": "add_observations",
            "arguments": {"project": "my-proj"},
        }
        result = _parse_mcp_arguments("use_mcp_tool", params)
        assert result["project"] == "my-proj"

    def test_returns_params_for_direct_call(self) -> None:
        params: dict[str, object] = {"project": "my-proj"}
        result = _parse_mcp_arguments("add_observations", params)
        assert result["project"] == "my-proj"

    def test_handles_invalid_json(self) -> None:
        params: dict[str, object] = {"arguments": "not json"}
        result = _parse_mcp_arguments("use_mcp_tool", params)
        assert result == {}


class TestMemoryPluginScopeValidation:
    def test_blocks_on_first_wrong_project_scope(
        self,
        plugin: MemoryPlugin,
        tmp_path: Path,
    ) -> None:
        repo = tmp_path / "my-repo"
        (repo / ".git").mkdir(parents=True)
        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(repo)])

        result = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="use_mcp_tool",
            parameters={
                "tool_name": "add_observations",
                "arguments": '{"project": "wrong-project", "entityName": "foo"}',
            },
        )
        assert result is not None
        assert result.block is not None
        assert "`wrong-project`" in result.block
        assert "`my-repo`" in result.block

    def test_block_message_tells_agent_to_retry_if_intentional(
        self,
        plugin: MemoryPlugin,
        tmp_path: Path,
    ) -> None:
        repo = tmp_path / "my-repo"
        (repo / ".git").mkdir(parents=True)
        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(repo)])

        result = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="use_mcp_tool",
            parameters={
                "tool_name": "add_observations",
                "arguments": '{"project": "wrong-project"}',
            },
        )
        assert result is not None
        assert result.block is not None
        assert "again" in result.block.lower()

    def test_warns_on_subsequent_wrong_project_scope(
        self,
        plugin: MemoryPlugin,
        tmp_path: Path,
    ) -> None:
        repo = tmp_path / "my-repo"
        (repo / ".git").mkdir(parents=True)
        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(repo)])

        plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="use_mcp_tool",
            parameters={
                "tool_name": "add_observations",
                "arguments": '{"project": "wrong-project"}',
            },
        )
        result = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="use_mcp_tool",
            parameters={
                "tool_name": "add_observations",
                "arguments": '{"project": "wrong-project"}',
            },
        )
        assert result is not None
        assert result.block is None
        assert len(result.notes) == 1
        assert "`wrong-project`" in result.notes[0]

    def test_blocks_each_new_wrong_project_once(
        self,
        plugin: MemoryPlugin,
        tmp_path: Path,
    ) -> None:
        repo = tmp_path / "my-repo"
        (repo / ".git").mkdir(parents=True)
        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(repo)])

        result_a = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="use_mcp_tool",
            parameters={
                "tool_name": "add_observations",
                "arguments": '{"project": "project-a"}',
            },
        )
        result_b = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="use_mcp_tool",
            parameters={
                "tool_name": "add_observations",
                "arguments": '{"project": "project-b"}',
            },
        )
        assert result_a is not None
        assert result_a.block is not None
        assert result_b is not None
        assert result_b.block is not None

    def test_allows_correct_project_scope(
        self,
        plugin: MemoryPlugin,
        tmp_path: Path,
    ) -> None:
        repo = tmp_path / "my-repo"
        (repo / ".git").mkdir(parents=True)
        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(repo)])

        result = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="use_mcp_tool",
            parameters={
                "tool_name": "add_observations",
                "arguments": '{"project": "my-repo"}',
            },
        )
        assert result is None

    def test_allows_global_scope(
        self,
        plugin: MemoryPlugin,
        tmp_path: Path,
    ) -> None:
        repo = tmp_path / "my-repo"
        (repo / ".git").mkdir(parents=True)
        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(repo)])

        result = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="use_mcp_tool",
            parameters={
                "tool_name": "create_entities",
                "arguments": '{"project": "global"}',
            },
        )
        assert result is None

    def test_skips_validation_when_scope_unknown(
        self,
        plugin: MemoryPlugin,
    ) -> None:
        result = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="use_mcp_tool",
            parameters={
                "tool_name": "add_observations",
                "arguments": '{"project": "anything"}',
            },
        )
        assert result is None


class TestMemoryPluginDatePrefixNudge:
    def test_flags_today_prefixed_observation_in_add_observations(
        self,
        plugin: MemoryPlugin,
    ) -> None:
        today = datetime.now(tz=UTC).strftime("%Y-%m-%d")
        result = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="add_observations",
            parameters={
                "project": "global",
                "entityName": "foo",
                "observations": [f"{today}: fact"],
            },
        )
        assert result is not None
        assert any("REDUNDANT LABEL" in note for note in result.notes)

    def test_flags_today_prefixed_new_text_in_edit_observation(
        self,
        plugin: MemoryPlugin,
    ) -> None:
        today = datetime.now(tz=UTC).strftime("%Y-%m-%d")
        result = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="edit_observation",
            parameters={
                "project": "global",
                "entityName": "foo",
                "observationHash": "abcd1234",
                "newText": f"{today}: fact",
            },
        )
        assert result is not None
        assert any("REDUNDANT LABEL" in note for note in result.notes)

    def test_flags_a_date_inside_a_label(
        self,
        plugin: MemoryPlugin,
    ) -> None:
        result = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="add_observations",
            parameters={
                "project": "global",
                "entityName": "foo",
                "observations": ["Design preference (26 Nov): fact"],
            },
        )
        assert result is not None
        assert any("Design preference (26 Nov): fact" in note for note in result.notes)

    def test_flags_a_label_repeating_the_provenance(
        self,
        plugin: MemoryPlugin,
    ) -> None:
        result = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="create_entities",
            parameters={
                "project": "global",
                "entities": [
                    {"name": "x", "entityType": "task", "provenance": "user", "observations": ["User decision: fact"]},
                ],
            },
        )
        assert result is not None
        assert any("User decision: fact" in note for note in result.notes)

    def test_does_not_flag_date_without_separator(
        self,
        plugin: MemoryPlugin,
    ) -> None:
        today = datetime.now(tz=UTC).strftime("%Y-%m-%d")
        result = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="add_observations",
            parameters={
                "project": "global",
                "entityName": "foo",
                "observations": [f"{today} fact"],
            },
        )
        assert result is None

    def test_flags_today_prefixed_observation_in_nested_create_entities(
        self,
        plugin: MemoryPlugin,
    ) -> None:
        today = datetime.now(tz=UTC).strftime("%Y-%m-%d")
        result = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="create_entities",
            parameters={
                "project": "global",
                "entities": [
                    {
                        "name": "foo",
                        "entityType": "note",
                        "observations": [f"{today}: fact"],
                    }
                ],
            },
        )
        assert result is not None
        assert any("REDUNDANT LABEL" in note for note in result.notes)

    def test_flags_today_prefixed_observation_via_use_mcp_tool_json_string(
        self,
        plugin: MemoryPlugin,
    ) -> None:
        today = datetime.now(tz=UTC).strftime("%Y-%m-%d")
        result = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="use_mcp_tool",
            parameters={
                "tool_name": "add_observations",
                "arguments": json.dumps({
                    "project": "global",
                    "entityName": "foo",
                    "observations": [f"{today}: fact"],
                }),
            },
        )
        assert result is not None
        assert any("REDUNDANT LABEL" in note for note in result.notes)

    def test_never_flags_merge_observations(
        self,
        plugin: MemoryPlugin,
    ) -> None:
        today = datetime.now(tz=UTC).strftime("%Y-%m-%d")
        result = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="merge_observations",
            parameters={
                "project": "global",
                "entityName": "foo",
                "sourceHash": f"{today}: fact",
                "targetHash": "abcd1234",
            },
        )
        assert result is None

    def test_never_flags_delete_observations(
        self,
        plugin: MemoryPlugin,
    ) -> None:
        today = datetime.now(tz=UTC).strftime("%Y-%m-%d")
        result = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="delete_observations",
            parameters={
                "project": "global",
                "entityName": "foo",
                "observations": [f"{today}: fact"],
            },
        )
        assert result is None

    def test_message_renders_count_and_first_example(
        self,
        plugin: MemoryPlugin,
    ) -> None:
        today = datetime.now(tz=UTC).strftime("%Y-%m-%d")
        result = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="add_observations",
            parameters={
                "project": "global",
                "entityName": "foo",
                "observations": [f"{today}: first fact", f"{today}: second fact"],
            },
        )
        assert result is not None
        assert len(result.notes) == 1
        note = result.notes[0]
        assert "2 observation(s)" in note
        assert f"{today}: first fact" in note

    def test_combines_repeated_scope_warning_with_redundant_label_note(
        self,
        plugin: MemoryPlugin,
        tmp_path: Path,
    ) -> None:
        today = datetime.now(tz=UTC).strftime("%Y-%m-%d")
        repo = tmp_path / "my-repo"
        (repo / ".git").mkdir(parents=True)
        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(repo)])

        plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="use_mcp_tool",
            parameters={
                "tool_name": "add_observations",
                "arguments": '{"project": "wrong-project", "entityName": "foo", "observations": ["irrelevant"]}',
            },
        )
        result = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="use_mcp_tool",
            parameters={
                "tool_name": "add_observations",
                "arguments": json.dumps({
                    "project": "wrong-project",
                    "entityName": "foo",
                    "observations": [f"{today}: fact"],
                }),
            },
        )
        assert result is not None
        assert result.block is None
        assert len(result.notes) == 2
        assert any("`wrong-project`" in note for note in result.notes)
        assert any("REDUNDANT LABEL" in note for note in result.notes)

    def test_block_precedence_preserved_with_date_prefix_present(
        self,
        plugin: MemoryPlugin,
        tmp_path: Path,
    ) -> None:
        today = datetime.now(tz=UTC).strftime("%Y-%m-%d")
        repo = tmp_path / "my-repo"
        (repo / ".git").mkdir(parents=True)
        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(repo)])

        result = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="use_mcp_tool",
            parameters={
                "tool_name": "add_observations",
                "arguments": json.dumps({
                    "project": "wrong-project",
                    "entityName": "foo",
                    "observations": [f"{today}: fact"],
                }),
            },
        )
        assert result is not None
        assert result.block is not None
        assert "`wrong-project`" in result.block
        assert result.notes == [_REDUNDANT_LABEL_WARNING.format(count=1, example=f"{today}: fact")]


class TestDerivesScopeFromWorkspaceRoots:
    def test_pre_tool_use_derives_scope_from_workspace_roots(
        self,
        plugin: MemoryPlugin,
        tmp_path: Path,
    ) -> None:
        repo = tmp_path / "my-repo"
        (repo / ".git").mkdir(parents=True)

        plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="read_file",
            parameters={},
            workspace_roots=[str(repo)],
        )
        assert get_scope("t1") == "my-repo"

    def test_post_tool_use_derives_scope_from_workspace_roots(
        self,
        plugin: MemoryPlugin,
        tmp_path: Path,
    ) -> None:
        repo = tmp_path / "my-repo"
        (repo / ".git").mkdir(parents=True)

        plugin.on_hook(
            "PostToolUse",
            task_id="t1",
            tool_name="read_file",
            parameters={},
            workspace_roots=[str(repo)],
        )
        assert get_scope("t1") == "my-repo"

    def test_scope_warning_fires_with_workspace_roots(
        self,
        plugin: MemoryPlugin,
        tmp_path: Path,
    ) -> None:
        repo = tmp_path / "my-repo"
        (repo / ".git").mkdir(parents=True)

        result = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="use_mcp_tool",
            parameters={
                "tool_name": "add_observations",
                "arguments": '{"project": "wrong-project"}',
            },
            workspace_roots=[str(repo)],
        )
        assert result is not None
        assert result.block is not None
        assert "`wrong-project`" in result.block
        assert "`my-repo`" in result.block

    def test_no_warning_when_workspace_roots_empty(
        self,
        plugin: MemoryPlugin,
    ) -> None:
        result = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="use_mcp_tool",
            parameters={
                "tool_name": "add_observations",
                "arguments": '{"project": "anything"}',
            },
            workspace_roots=[],
        )
        assert result is None

    def test_does_not_override_existing_scope(
        self,
        plugin: MemoryPlugin,
        tmp_path: Path,
    ) -> None:
        repo_a = tmp_path / "repo-a"
        repo_b = tmp_path / "repo-b"
        (repo_a / ".git").mkdir(parents=True)
        (repo_b / ".git").mkdir(parents=True)

        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(repo_a)])
        assert get_scope("t1") == "repo-a"

        plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="read_file",
            parameters={},
            workspace_roots=[str(repo_b)],
        )
        assert get_scope("t1") == "repo-a"


class TestIsMemoryRead:
    @pytest.mark.parametrize("name", _READ_TOOL_NAMES)
    def test_bare_name_is_read(self, name: str) -> None:
        assert _is_memory_read(name, {})

    @pytest.mark.parametrize("name", _READ_TOOL_NAMES)
    def test_prefixed_claude_code_name_is_read(self, name: str) -> None:
        assert _is_memory_read(f"mcp__memory__{name}", {})

    @pytest.mark.parametrize("name", _READ_TOOL_NAMES)
    def test_use_mcp_tool_form_is_read(self, name: str) -> None:
        assert _is_memory_read("use_mcp_tool", {"tool_name": name})

    def test_write_tool_is_not_read(self) -> None:
        assert not _is_memory_read("mcp__memory__create_entities", {})
        assert not _is_memory_read("use_mcp_tool", {"tool_name": "add_observations"})

    def test_non_memory_tool_is_not_read(self) -> None:
        assert not _is_memory_read("read_file", {})


class TestEveryRegisteredToolIsClassified:
    @pytest.mark.parametrize(("name", "read_only"), sorted(_REGISTERED_READ_ONLY.items()))
    def test_registered_tool_is_classified_by_its_annotation(self, name: str, read_only: bool) -> None:
        assert _is_memory_read(f"mcp__memory__{name}", {}) is read_only
        assert _is_memory_write(f"mcp__memory__{name}", {}) is not read_only


class TestIsFileEdit:
    @pytest.mark.parametrize("name", _EDIT_TOOL_NAMES)
    def test_bare_name_is_edit(self, name: str) -> None:
        assert _is_file_edit(name)

    @pytest.mark.parametrize("name", _EDIT_TOOL_NAMES)
    def test_prefixed_name_is_edit(self, name: str) -> None:
        assert _is_file_edit(f"mcp__memory__{name}")

    def test_read_tool_is_not_edit(self) -> None:
        assert not _is_file_edit("read_file")
        assert not _is_file_edit("execute_command")


class TestMemoryReadsNotGated:
    @pytest.mark.parametrize("name", _READ_TOOL_NAMES)
    def test_pre_tool_use_read_not_blocked(self, plugin: MemoryPlugin, name: str) -> None:
        with patch("mcp_memory.hooks.plugin.should_block", return_value=True):
            result = plugin.on_hook(
                "PreToolUse",
                task_id="t1",
                tool_name=f"mcp__memory__{name}",
                parameters={},
            )
        assert result is None

    @pytest.mark.parametrize("name", _READ_TOOL_NAMES)
    def test_pre_tool_use_read_via_use_mcp_tool_not_blocked(self, plugin: MemoryPlugin, name: str) -> None:
        with patch("mcp_memory.hooks.plugin.should_block", return_value=True):
            result = plugin.on_hook(
                "PreToolUse",
                task_id="t1",
                tool_name="use_mcp_tool",
                parameters={"tool_name": name},
            )
        assert result is None

    @pytest.mark.parametrize("name", _READ_TOOL_NAMES)
    def test_pre_mcp_tool_use_read_not_blocked(self, plugin: MemoryPlugin, name: str) -> None:
        with patch("mcp_memory.hooks.plugin.should_block", return_value=True):
            result = plugin.on_hook(
                "PreMcpToolUse",
                task_id="t1",
                mcp_tool_name=name,
            )
        assert result is None or result.block is None

    def test_non_memory_tool_still_blocked(self, plugin: MemoryPlugin) -> None:
        with (
            patch("mcp_memory.hooks.plugin.should_block", return_value=True),
            patch("mcp_memory.hooks.plugin._is_memory_server_reachable", return_value=True),
        ):
            result = plugin.on_hook(
                "PreToolUse",
                task_id="t1",
                tool_name="execute_command",
                parameters={},
            )
        assert result is not None
        assert result.block is not None


class TestContextWindowInjection:
    def _call(self, plugin: MemoryPlugin, tool: str = "search_nodes", task_id: str = "t1") -> HookResult | None:
        plugin.on_hook("PreToolUse", tool_name="use_mcp_tool", parameters={}, task_id=task_id)
        return plugin.on_hook("PreMcpToolUse", mcp_tool_name=tool, mcp_arguments={"query": "q"}, task_id=task_id)

    def test_deduped_read_gets_stable_window_and_other_tools_nothing(self, plugin: MemoryPlugin) -> None:
        first = self._call(plugin).updated_input
        plugin.on_hook("PreToolUse", task_id="t1", tool_name="read_file", parameters={})
        second = self._call(plugin).updated_input
        assert first["query"] == "q"
        assert first["context_window_id"] == second["context_window_id"]
        assert second["context_turn"] == first["context_turn"] + 2
        assert self._call(plugin, tool="list_metadata") is None

    def test_subagent_and_new_task_start_get_new_windows(self) -> None:
        plugin = _real_plugin()
        main = self._call(plugin).updated_input["context_window_id"]
        assert self._call(plugin, task_id="t1:agent1").updated_input["context_window_id"] != main
        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[], source="compact")
        assert self._call(plugin).updated_input["context_window_id"] != main


class TestReadOnlyAgentExemption:
    def test_explore_subagent_not_blocked(self, plugin: MemoryPlugin) -> None:
        with patch("mcp_memory.hooks.plugin.should_block", return_value=True):
            result = plugin.on_hook(
                "PreToolUse",
                task_id="t1",
                tool_name="read_file",
                parameters={},
                agent_type="Explore",
            )
        assert result is None

    def test_plan_subagent_not_blocked(self, plugin: MemoryPlugin) -> None:
        with patch("mcp_memory.hooks.plugin.should_block", return_value=True):
            result = plugin.on_hook(
                "PreToolUse",
                task_id="t1",
                tool_name="read_file",
                parameters={},
                agent_type="Plan",
            )
        assert result is None

    def test_main_thread_still_blocked(self, plugin: MemoryPlugin) -> None:
        with (
            patch("mcp_memory.hooks.plugin.should_block", return_value=True),
            patch("mcp_memory.hooks.plugin._is_memory_server_reachable", return_value=True),
        ):
            result = plugin.on_hook(
                "PreToolUse",
                task_id="t1",
                tool_name="read_file",
                parameters={},
                agent_type="",
            )
        assert result is not None
        assert result.block is not None

    def test_non_allowlisted_subagent_not_blocked(self, plugin: MemoryPlugin) -> None:
        # Any subagent (non-empty agent_type) is never hard-blocked: persistence is a
        # main-thread concern and blocking a subagent only deadlocks it. The block applies
        # to the main loop only.
        with patch("mcp_memory.hooks.plugin.should_block", return_value=True):
            result = plugin.on_hook(
                "PreToolUse",
                task_id="t1",
                tool_name="read_file",
                parameters={},
                agent_type="general-purpose",
                agent_id="sub1",
            )
        assert result is None

    def test_non_allowlisted_subagent_write_still_scope_checked(self, plugin: MemoryPlugin, tmp_path: Path) -> None:
        # Subagents skip the hard block but still get scope-mismatch protection on writes.
        repo = tmp_path / "my-repo"
        (repo / ".git").mkdir(parents=True)
        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(repo)])
        result = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="mcp__memory__add_observations",
            parameters={"project": "wrong-project"},
            agent_type="general-purpose",
        )
        assert result is not None
        assert result.block is not None
        assert "`wrong-project`" in result.block

    def test_pre_mcp_tool_use_non_allowlisted_subagent_not_blocked(self, plugin: MemoryPlugin) -> None:
        with patch("mcp_memory.hooks.plugin.should_block", return_value=True):
            result = plugin.on_hook(
                "PreMcpToolUse",
                task_id="t1",
                mcp_tool_name="read_file",
                agent_type="general-purpose",
                agent_id="sub1",
            )
        assert result is None

    def test_post_tool_use_does_not_increment_for_non_allowlisted_subagent(self) -> None:
        with (
            patch("mcp_memory.hooks.plugin.clear"),
            patch("mcp_memory.hooks.plugin.reset"),
            patch("mcp_memory.hooks.plugin.increment") as mock_increment,
        ):
            plugin = MemoryPlugin()
            result = plugin.on_hook(
                "PostToolUse",
                task_id="t1",
                tool_name="read_file",
                parameters={},
                agent_type="general-purpose",
                agent_id="sub1",
            )
        mock_increment.assert_not_called()
        assert result is None

    def test_pre_mcp_tool_use_exempt_for_explore(self, plugin: MemoryPlugin) -> None:
        with patch("mcp_memory.hooks.plugin.should_block", return_value=True):
            result = plugin.on_hook(
                "PreMcpToolUse",
                task_id="t1",
                mcp_tool_name="read_file",
                agent_type="Explore",
            )
        assert result is None

    def test_post_tool_use_does_not_increment_for_explore(self) -> None:
        with (
            patch("mcp_memory.hooks.plugin.clear"),
            patch("mcp_memory.hooks.plugin.reset"),
            patch("mcp_memory.hooks.plugin.increment") as mock_increment,
        ):
            plugin = MemoryPlugin()
            result = plugin.on_hook(
                "PostToolUse",
                task_id="t1",
                tool_name="read_file",
                parameters={},
                agent_type="Explore",
            )
        mock_increment.assert_not_called()
        assert result is None

    def test_env_var_extends_allowlist(
        self, settings: Callable[..., None], plugin: MemoryPlugin, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        settings(readonly_agents=["code-reviewer", "security-reviewer"])
        with patch("mcp_memory.hooks.plugin.should_block", return_value=True):
            result = plugin.on_hook(
                "PreToolUse",
                task_id="t1",
                tool_name="read_file",
                parameters={},
                agent_type="security-reviewer",
            )
        assert result is None


class TestSubagentMemoryWritesBlocked:
    @pytest.mark.parametrize("agent_type", ["general-purpose", "Explore"])
    def test_subagent_write_blocked(self, plugin: MemoryPlugin, agent_type: str) -> None:
        result = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="mcp__memory__add_observations",
            parameters={},
            agent_type=agent_type,
            agent_id="sub1",
        )
        assert result is not None
        assert result.block is not None
        assert "lead" in result.block

    @pytest.mark.parametrize("agent_type", ["general-purpose", "Explore"])
    def test_pre_mcp_tool_use_subagent_write_blocked(self, plugin: MemoryPlugin, agent_type: str) -> None:
        result = plugin.on_hook(
            "PreMcpToolUse",
            task_id="t1",
            mcp_tool_name="create_entities",
            agent_type=agent_type,
            agent_id="sub1",
        )
        assert result is not None
        assert result.block is not None

    @pytest.mark.parametrize("hook", ["PreToolUse", "PreMcpToolUse"])
    def test_subagent_read_allowed(self, plugin: MemoryPlugin, hook: str) -> None:
        result = plugin.on_hook(
            hook,
            task_id="t1",
            tool_name="mcp__memory__search_nodes",
            mcp_tool_name="search_nodes",
            parameters={},
            agent_id="sub1",
        )
        assert result is None or result.block is None

    @pytest.mark.parametrize("tool", ["add_observations", "vote"])
    def test_main_thread_write_allowed(self, plugin: MemoryPlugin, tool: str) -> None:
        result = plugin.on_hook("PreToolUse", task_id="t1", tool_name=f"mcp__memory__{tool}", parameters={})
        assert result is None or result.block is None

    def test_flag_off_allows_subagent_write(
        self, settings: Callable[..., None], plugin: MemoryPlugin, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        settings(allow_subagent_writes=True)
        result = plugin.on_hook(
            "PreToolUse",
            task_id="t1",
            tool_name="mcp__memory__add_observations",
            parameters={},
            agent_id="sub1",
        )
        assert result is None or result.block is None


class TestSubagentIdentification:
    def test_agent_id_without_agent_type_is_subagent(self, plugin: MemoryPlugin) -> None:
        with patch("mcp_memory.hooks.plugin.should_block", return_value=True):
            result = plugin.on_hook(
                "PreToolUse",
                task_id="t1",
                tool_name="execute_command",
                parameters={},
                agent_id="abc123",
            )
        assert result is None

    def test_agent_type_without_agent_id_is_not_subagent(self, plugin: MemoryPlugin) -> None:
        with (
            patch("mcp_memory.hooks.plugin.should_block", return_value=True),
            patch("mcp_memory.hooks.plugin._is_memory_server_reachable", return_value=True),
        ):
            result = plugin.on_hook(
                "PreToolUse",
                task_id="t1",
                tool_name="execute_command",
                parameters={},
                agent_type="main",
            )
        assert result is not None
        assert result.block is not None


class TestHeavyDreamNudge:
    def test_memory_write_resets_counter(self) -> None:
        with (
            patch("mcp_memory.hooks.plugin.clear"),
            patch("mcp_memory.hooks.plugin.reset") as mock_reset,
            patch("mcp_memory.hooks.plugin.record_write") as mock_record,
        ):
            plugin = MemoryPlugin()
            plugin.on_hook(
                "PostToolUse",
                task_id="t1",
                tool_name="mcp__memory__create_entities",
                parameters={"project": "global", "entities": []},
            )
        mock_reset.assert_called_once_with("t1")
        mock_record.assert_called_once_with()

    def test_use_mcp_tool_memory_write_resets_counter(self) -> None:
        with (
            patch("mcp_memory.hooks.plugin.clear"),
            patch("mcp_memory.hooks.plugin.reset") as mock_reset,
            patch("mcp_memory.hooks.plugin.record_write"),
        ):
            MemoryPlugin().on_hook(
                "PostToolUse",
                task_id="t1",
                tool_name="use_mcp_tool",
                parameters={"server_name": "memory", "tool_name": "create_entities", "arguments": {}},
            )
        mock_reset.assert_called_once_with("t1")

    def test_state_write_flag_on_non_memory_tool_does_not_reset_counter(self) -> None:
        with (
            patch("mcp_memory.hooks.plugin.clear"),
            patch("mcp_memory.hooks.plugin.reset") as mock_reset,
            patch("mcp_memory.hooks.plugin.increment") as mock_increment,
            patch("mcp_memory.hooks.plugin.has_edited", return_value=True),
        ):
            MemoryPlugin().on_hook(
                "PostToolUse", task_id="t1", tool_name="read_file", parameters={}, is_state_write=True
            )
        mock_reset.assert_not_called()
        mock_increment.assert_called_once_with("t1")

    def test_user_prompt_emits_nudge_and_resets_when_due(self) -> None:
        with (
            patch("mcp_memory.hooks.plugin.should_nudge", return_value=True),
            patch("mcp_memory.hooks.plugin.reset_review") as mock_reset,
        ):
            plugin = MemoryPlugin()
            result = plugin.on_hook("UserPromptSubmit", task_id="t1")
        assert result is not None
        assert len(result.notes) == 1
        note = result.notes[0]
        assert "mcp-memory dream heavy" in note
        assert "user" in note.lower()
        mock_reset.assert_called_once_with()

    def test_user_prompt_skips_nudge_when_the_server_runs_heavy_dreams(self, api: FakeApi) -> None:
        api.results["dream-heavy"] = True
        with (
            patch("mcp_memory.hooks.plugin.should_nudge", return_value=True),
            patch("mcp_memory.hooks.plugin.reset_review") as mock_reset,
        ):
            result = MemoryPlugin().on_hook("UserPromptSubmit", task_id="t1")
        assert result is None
        mock_reset.assert_not_called()

    def test_user_prompt_does_not_ask_the_server_when_not_due(self, api: FakeApi) -> None:
        with patch("mcp_memory.hooks.plugin.should_nudge", return_value=False):
            MemoryPlugin().on_hook("UserPromptSubmit", task_id="t1")
        assert ("dream-heavy", None) not in api.calls

    def test_user_prompt_no_nudge_when_not_due(self) -> None:
        with (
            patch("mcp_memory.hooks.plugin.should_nudge", return_value=False),
            patch("mcp_memory.hooks.plugin.reset_review") as mock_reset,
        ):
            plugin = MemoryPlugin()
            result = plugin.on_hook("UserPromptSubmit", task_id="t1")
        assert result is None
        mock_reset.assert_not_called()


class TestProfanityNudge:
    def _note(self, message: str, verdict: bool, monkeypatch: pytest.MonkeyPatch) -> str:
        """Fire the nudge with a mocked profanity verdict and return the frustration note."""
        monkeypatch.setattr("better_profanity.profanity.contains_profanity", lambda _message: verdict)
        with patch("mcp_memory.hooks.plugin.should_nudge", return_value=False):
            plugin = MemoryPlugin()
            result = plugin.on_hook("UserPromptSubmit", task_id="t1", message=message)
        assert result is not None
        return next(note for note in result.notes if _FRUSTRATION_MARKER in note)

    @_needs_profanity_check
    @_needs_frustration_check
    def test_fires_when_profanity_detected(self, monkeypatch: pytest.MonkeyPatch) -> None:
        note = self._note("this is broken", True, monkeypatch)
        assert "[elevated]" in note
        assert "vote=2" in note
        assert "profanity" in note

    @_needs_profanity_check
    @_needs_frustration_check
    def test_fires_every_time_with_no_debounce(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr("better_profanity.profanity.contains_profanity", lambda _message: True)
        with patch("mcp_memory.hooks.plugin.should_nudge", return_value=False):
            plugin = MemoryPlugin()
            first = plugin.on_hook("UserPromptSubmit", task_id="t1", message="forget this")
            second = plugin.on_hook("UserPromptSubmit", task_id="t1", message="forget this")
        assert first is not None
        assert any(_FRUSTRATION_MARKER in note for note in first.notes)
        assert second is not None
        assert any(_FRUSTRATION_MARKER in note for note in second.notes)

    def test_absent_when_negative_and_not_shouting(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr("better_profanity.profanity.contains_profanity", lambda _message: False)
        with patch("mcp_memory.hooks.plugin.should_nudge", return_value=False):
            plugin = MemoryPlugin()
            result = plugin.on_hook("UserPromptSubmit", task_id="t1", message="can you check the parser")
        assert result is None

    @_needs_frustration_check
    def test_fires_on_repeated_punct_when_negative_and_not_shouting(self, monkeypatch: pytest.MonkeyPatch) -> None:
        note = self._note("really???", False, monkeypatch)
        assert "[mild]" in note
        assert "vote=1" in note
        assert "repeated punctuation" in note

    def test_repeated_punct_false_positive_does_not_fire_nudge(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr("better_profanity.profanity.contains_profanity", lambda _message: False)
        with patch("mcp_memory.hooks.plugin.should_nudge", return_value=False):
            plugin = MemoryPlugin()
            result = plugin.on_hook("UserPromptSubmit", task_id="t1", message="self.config.value.thing")
        assert result is None

    @pytest.mark.parametrize(
        "message",
        [
            "oh for fricks sake",
            "this is fricking broken",
            "what the frick",
            "stop being so darn useless",
            "that's flipping wrong again",
            "sheesh",
            "what in tarnation",
            "oh gosh",
            "gadzooks",
            "geez",
            "oh jeez",
        ],
    )
    @_needs_frustration_check
    def test_fires_on_minced_oath_when_negative_and_not_shouting(
        self, message: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        note = self._note(message, False, monkeypatch)
        assert "[mild]" in note
        assert "vote=1" in note
        assert "a minced oath" in note

    @pytest.mark.parametrize(
        "message",
        [
            "can you check the parser",
            "the sparse matrix is fine",
            "add sodium to the fixture",
            "there is a danger here",
            "checking the darning logic",
            "the heckler tests are flaky",
            "use a goshawk image",
            "that geezer wrote the original parser",
            "freaking out about the parser",
        ],
    )
    def test_word_boundaries_do_not_false_trigger(self, message: str, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr("better_profanity.profanity.contains_profanity", lambda _message: False)
        with patch("mcp_memory.hooks.plugin.should_nudge", return_value=False):
            plugin = MemoryPlugin()
            result = plugin.on_hook("UserPromptSubmit", task_id="t1", message=message)
        assert result is None

    @pytest.mark.parametrize(
        "message",
        [
            "can you check the parser",
            "the sparse matrix is fine",
            "add sodium to the fixture",
            "this legacy code is horrible",
            "the tests failed badly",
            "this class needs a method",
        ],
    )
    def test_real_classifier_no_false_positive(self, message: str) -> None:
        with patch("mcp_memory.hooks.plugin.should_nudge", return_value=False):
            plugin = MemoryPlugin()
            result = plugin.on_hook("UserPromptSubmit", task_id="t1", message=message)
        assert result is None

    @_needs_frustration_check
    def test_minced_oath_alone_is_mild(self, monkeypatch: pytest.MonkeyPatch) -> None:
        note = self._note("geez", False, monkeypatch)
        assert "[mild]" in note
        assert "vote=1" in note
        assert "a minced oath" in note

    @_needs_frustration_check
    def test_caps_shouting_alone_is_elevated(self, monkeypatch: pytest.MonkeyPatch) -> None:
        note = self._note("WHY IS THIS STILL BROKEN", False, monkeypatch)
        assert "[elevated]" in note
        assert "vote=2" in note
        assert "all-caps shouting" in note

    @_needs_frustration_check
    def test_caps_plus_punct_is_elevated_and_names_both(self, monkeypatch: pytest.MonkeyPatch) -> None:
        note = self._note("WHY IS THIS BROKEN!!!", False, monkeypatch)
        assert "[elevated]" in note
        assert "vote=2" in note
        assert "all-caps shouting" in note
        assert "repeated punctuation" in note

    @_needs_frustration_check
    def test_minced_plus_punct_is_elevated(self, monkeypatch: pytest.MonkeyPatch) -> None:
        note = self._note("geez really???", False, monkeypatch)
        assert "[elevated]" in note
        assert "vote=2" in note

    @_needs_profanity_check
    @_needs_frustration_check
    def test_profanity_plus_caps_is_strong(self, monkeypatch: pytest.MonkeyPatch) -> None:
        note = self._note("WHY IS THIS BROKEN", True, monkeypatch)
        assert "[strong]" in note
        assert "vote=3" in note

    @_needs_profanity_check
    @_needs_frustration_check
    def test_all_three_signals_is_strong_and_names_all(self, monkeypatch: pytest.MonkeyPatch) -> None:
        note = self._note("WHY IS THIS BROKEN!!!", True, monkeypatch)
        assert "[strong]" in note
        assert "vote=3" in note
        assert "profanity" in note
        assert "all-caps shouting" in note
        assert "repeated punctuation" in note

    @_needs_frustration_check
    def test_two_mild_signals_do_not_reach_strong(self, monkeypatch: pytest.MonkeyPatch) -> None:
        note = self._note("geez really???", False, monkeypatch)
        assert "[strong]" not in note

    @_needs_frustration_check
    def test_lone_minced_oath_does_not_reach_elevated(self, monkeypatch: pytest.MonkeyPatch) -> None:
        note = self._note("geez", False, monkeypatch)
        assert "[mild]" in note
        assert "[elevated]" not in note

    @_needs_profanity_check
    @_needs_frustration_check
    def test_tier_fires_every_time_with_no_debounce(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr("better_profanity.profanity.contains_profanity", lambda _message: True)
        with patch("mcp_memory.hooks.plugin.should_nudge", return_value=False):
            plugin = MemoryPlugin()
            first = plugin.on_hook("UserPromptSubmit", task_id="t1", message="WHY IS THIS BROKEN")
            second = plugin.on_hook("UserPromptSubmit", task_id="t1", message="WHY IS THIS BROKEN")
        assert first is not None
        assert any("[strong]" in note for note in first.notes)
        assert second is not None
        assert any("[strong]" in note for note in second.notes)


class TestHasRepeatedPunct:
    @pytest.mark.parametrize(
        "message",
        [
            "really???",
            "what?!",
            "wow!!",
            "this is broken again!!!",
            "seriously!?",
            "what?!?!",
            "why!!!",
        ],
    )
    def test_true_for_repeated_runs(self, message: str) -> None:
        assert _has_repeated_punct(message)

    @pytest.mark.parametrize(
        "message",
        [
            "wow!",
            "does this work?",
            "self.config.value.thing",
            "add a, b, c, and d",
            "hmm... let me think",
        ],
    )
    def test_false_otherwise(self, message: str) -> None:
        assert not _has_repeated_punct(message)


class TestIsCapsShouting:
    @pytest.mark.parametrize("message", ["WHY IS THIS STILL BROKEN", "WHAT", "API", "WHAT?!"])
    def test_true_for_sustained_caps(self, message: str) -> None:
        assert _is_caps_shouting(message)

    @pytest.mark.parametrize(
        "message",
        [
            "call the API please",
            "does the SQL query work",
            "really???",
            "Can you take a look at the parser please",
            "upgrade to 1.2.3 please",
            "check /usr/local/lib/python3.12/site-packages",
            "does the JSON parser handle this",
            "I",
            "A",
        ],
    )
    def test_false_otherwise(self, message: str) -> None:
        assert not _is_caps_shouting(message)


class TestFrustrationTier:
    @pytest.mark.parametrize(
        ("weight", "expected"),
        [
            (1, ("mild", 1)),
            (2, ("elevated", 2)),
            (3, ("elevated", 2)),
            (4, ("strong", 3)),
            (5, ("strong", 3)),
        ],
    )
    def test_tier_for_weight(self, weight: int, expected: tuple[str, int]) -> None:
        assert _frustration_tier(weight) == expected


class TestMemoryReadsDoNotIncrement:
    @pytest.mark.parametrize("name", _READ_TOOL_NAMES)
    def test_post_tool_use_read_does_not_increment(self, name: str) -> None:
        with (
            patch("mcp_memory.hooks.plugin.clear"),
            patch("mcp_memory.hooks.plugin.reset"),
            patch("mcp_memory.hooks.plugin.increment") as mock_increment,
        ):
            plugin = MemoryPlugin()
            plugin.on_hook(
                "PostToolUse",
                task_id="t1",
                tool_name=f"mcp__memory__{name}",
                parameters={},
            )
        mock_increment.assert_not_called()

    def test_post_tool_use_non_memory_tool_increments(self) -> None:
        with (
            patch("mcp_memory.hooks.plugin.clear"),
            patch("mcp_memory.hooks.plugin.reset"),
            patch("mcp_memory.hooks.plugin.increment") as mock_increment,
            patch("mcp_memory.hooks.plugin.has_edited", return_value=True),
        ):
            plugin = MemoryPlugin()
            plugin.on_hook(
                "PostToolUse",
                task_id="t1",
                tool_name="read_file",
                parameters={},
            )
        mock_increment.assert_called_once_with("t1")


class TestFileEditsReducedWeight:
    @pytest.mark.parametrize("name", _EDIT_TOOL_NAMES)
    def test_post_tool_use_edit_increments_by_weight(self, name: str) -> None:
        with (
            patch("mcp_memory.hooks.plugin.clear"),
            patch("mcp_memory.hooks.plugin.reset"),
            patch("mcp_memory.hooks.plugin.increment") as mock_increment,
        ):
            plugin = MemoryPlugin()
            plugin.on_hook(
                "PostToolUse",
                task_id="t1",
                tool_name=name,
                parameters={},
            )
        mock_increment.assert_called_once_with("t1", _EDIT_TOOL_WEIGHT)

    def test_post_tool_use_edit_updates_scope(self, plugin: MemoryPlugin, tmp_path: Path) -> None:
        repo_a = tmp_path / "repo-a"
        repo_b = tmp_path / "repo-b"
        (repo_a / ".git").mkdir(parents=True)
        (repo_b / ".git").mkdir(parents=True)

        plugin.on_hook("TaskStart", task_id="t1", workspace_roots=[str(repo_a)])
        with _registered_paths({repo_b: "repo-b"}):
            plugin.on_hook(
                "PostToolUse",
                task_id="t1",
                tool_name="replace_in_file",
                parameters={"path": str(repo_b / "src" / "file.py")},
            )
        assert get_scope("t1") == "repo-b"

    def test_pre_tool_use_edit_still_blockable(self, plugin: MemoryPlugin) -> None:
        with (
            patch("mcp_memory.hooks.plugin.should_block", return_value=True),
            patch("mcp_memory.hooks.plugin._is_memory_server_reachable", return_value=True),
        ):
            result = plugin.on_hook(
                "PreToolUse",
                task_id="t1",
                tool_name="replace_in_file",
                parameters={},
            )
        assert result is not None
        assert result.block is not None

    def test_env_var_extends_edit_tools(
        self, settings: Callable[..., None], plugin: MemoryPlugin, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        settings(edit_tools=["apply_patch", "str_replace"])
        with (
            patch("mcp_memory.hooks.plugin.clear"),
            patch("mcp_memory.hooks.plugin.reset"),
            patch("mcp_memory.hooks.plugin.increment") as mock_increment,
        ):
            plugin.on_hook(
                "PostToolUse",
                task_id="t1",
                tool_name="apply_patch",
                parameters={},
            )
        mock_increment.assert_called_once_with("t1", _EDIT_TOOL_WEIGHT)

    def test_wrapper_tool_is_gated_and_counted_as_one_call(self, plugin: MemoryPlugin) -> None:
        parameters = {"code": "await tools.mcp__semble__search({})"}
        with (
            patch("mcp_memory.hooks.plugin.should_block", return_value=True),
            patch("mcp_memory.hooks.plugin._is_memory_server_reachable", return_value=True),
        ):
            blocked = plugin.on_hook("PreToolUse", task_id="t1", tool_name="codemode", parameters=parameters)
        with (
            patch("mcp_memory.hooks.plugin.increment") as mock_increment,
            patch("mcp_memory.hooks.plugin.has_edited", return_value=True),
        ):
            plugin.on_hook("PostToolUse", task_id="t1", tool_name="codemode", parameters=parameters)
        assert blocked is not None
        assert blocked.block is not None
        mock_increment.assert_called_once_with("t1")

    @pytest.mark.parametrize("tool_name", ["codemode", "run_script"])
    def test_wrapper_tool_naming_a_memory_write_is_neither_gated_nor_counted(
        self, settings: Callable[..., None], plugin: MemoryPlugin, monkeypatch: pytest.MonkeyPatch, tool_name: str
    ) -> None:
        settings(wrapper_tools=["batch", "run_script"])
        parameters = {"code": "await tools.mcp__memory__add_observations({})"}
        with (
            patch("mcp_memory.hooks.plugin.should_block", return_value=True),
            patch("mcp_memory.hooks.plugin._is_memory_server_reachable", return_value=True),
            patch("mcp_memory.hooks.plugin.increment") as mock_increment,
        ):
            gated = plugin.on_hook("PreToolUse", task_id="t1", tool_name=tool_name, parameters=parameters)
            plugin.on_hook("PostToolUse", task_id="t1", tool_name=tool_name, parameters=parameters)
        assert gated is None
        mock_increment.assert_not_called()

    @pytest.mark.parametrize("tool_name", [*sorted(BOOKKEEPING_TOOLS | SKILL_TOOLS | MESSAGE_TOOLS), "other_tool"])
    def test_bookkeeping_tool_is_not_counted_but_still_gated(
        self, settings: Callable[..., None], plugin: MemoryPlugin, monkeypatch: pytest.MonkeyPatch, tool_name: str
    ) -> None:
        settings(uncounted_tools=["note_tool", "other_tool"])
        with (
            patch("mcp_memory.hooks.plugin.has_edited", return_value=True),
            patch("mcp_memory.hooks.plugin.should_block", return_value=True),
            patch("mcp_memory.hooks.plugin._is_memory_server_reachable", return_value=True),
            patch("mcp_memory.hooks.plugin.increment") as mock_increment,
        ):
            gated = plugin.on_hook("PreToolUse", task_id="t1", tool_name=tool_name, parameters={})
            plugin.on_hook("PostToolUse", task_id="t1", tool_name=tool_name, parameters={})
        assert gated is not None
        assert gated.block is not None
        mock_increment.assert_not_called()

    @pytest.mark.parametrize(
        ("hook_name", "call"),
        [
            ("PreToolUse", {"tool_name": "use_mcp_tool", "parameters": {"tool_name": "search", "arguments": "{}"}}),
            ("PreMcpToolUse", {"mcp_tool_name": "search", "mcp_arguments": "{}"}),
            ("PostToolUse", {"tool_name": "use_mcp_tool", "parameters": {"tool_name": "search", "arguments": "{}"}}),
        ],
    )
    def test_call_made_inside_a_wrapper_is_neither_gated_nor_counted(
        self, plugin: MemoryPlugin, hook_name: str, call: dict[str, object]
    ) -> None:
        with (
            patch("mcp_memory.hooks.plugin.should_block", return_value=True),
            patch("mcp_memory.hooks.plugin._is_memory_server_reachable", return_value=True),
            patch("mcp_memory.hooks.plugin.increment") as mock_increment,
        ):
            result = plugin.on_hook(hook_name, task_id="t1", parent_tool_call_id="call-1", **call)
        assert result is None
        mock_increment.assert_not_called()


class TestMemoryGateWaitsForFirstFileEdit:
    def test_lookup_only_session_gets_no_reminder_and_no_block(self, live_plugin: MemoryPlugin) -> None:
        for _ in range(_MEMORY_BLOCK_THRESHOLD * 2):
            for hook in ("PostToolUse", "PreToolUse"):
                assert live_plugin.on_hook(hook, task_id="t1", tool_name="execute_command", parameters={}) is None

    def test_session_is_gated_once_a_file_edit_is_made(self, live_plugin: MemoryPlugin) -> None:
        live_plugin.on_hook("PostToolUse", task_id="t1", tool_name="write_to_file", parameters={})
        for _ in range(_MEMORY_BLOCK_THRESHOLD):
            live_plugin.on_hook("PostToolUse", task_id="t1", tool_name="execute_command", parameters={})
        blocked = live_plugin.on_hook("PreToolUse", task_id="t1", tool_name="execute_command", parameters={})
        assert blocked is not None
        assert blocked.block is not None


_SUCCESS_TEXT = json.dumps({"message": "Created 1 entities in project 'proj'."}, separators=(",", ":"))
_ERROR_TEXT = "Entity type 'knowledge' requires at least one relation."


class TestFailedMemoryWriteKeepsTheGate:
    @staticmethod
    def _gate_session(plugin: MemoryPlugin) -> None:
        plugin.on_hook("PostToolUse", task_id="t1", tool_name="write_to_file", parameters={})
        for _ in range(_MEMORY_BLOCK_THRESHOLD):
            plugin.on_hook("PostToolUse", task_id="t1", tool_name="execute_command", parameters={})

    @staticmethod
    def _write_memory(plugin: MemoryPlugin, tool_result: str) -> None:
        entity = {"name": "knowledge/thing", "entityType": "knowledge", "observations": ["x"]}
        plugin.on_hook(
            "PostToolUse",
            task_id="t1",
            tool_name="mcp__memory__create_entities",
            parameters={"project": "proj", "entities": [entity]},
            tool_result=tool_result,
        )

    @staticmethod
    def _next_command(plugin: MemoryPlugin) -> HookResult | None:
        return plugin.on_hook("PreToolUse", task_id="t1", tool_name="execute_command", parameters={})

    def test_failed_write_leaves_the_session_blocked(self, live_plugin: MemoryPlugin) -> None:
        self._gate_session(live_plugin)
        self._write_memory(live_plugin, "Invalid kind 'bogus'")
        blocked = self._next_command(live_plugin)
        assert blocked is not None
        assert blocked.block is not None

    def test_successful_write_lifts_the_block(self, live_plugin: MemoryPlugin) -> None:
        self._gate_session(live_plugin)
        self._write_memory(live_plugin, json.dumps({"created": 1}))
        assert self._next_command(live_plugin) is None

    @pytest.mark.parametrize(
        "tool_result",
        [
            pytest.param(
                str([{"Json": {"content": [{"type": "text", "text": _SUCCESS_TEXT}], "isError": False}}]),
                id="json-item",
            ),
            pytest.param(str([{"Text": _SUCCESS_TEXT}]), id="text-item"),
            pytest.param(str([_SUCCESS_TEXT]), id="string-list"),
        ],
    )
    def test_successful_write_in_a_wrapped_result_lifts_the_block(
        self, live_plugin: MemoryPlugin, tool_result: str
    ) -> None:
        self._gate_session(live_plugin)
        self._write_memory(live_plugin, tool_result)
        assert self._next_command(live_plugin) is None

    @pytest.mark.parametrize(
        "tool_result",
        [
            pytest.param(
                str([{"Json": {"content": [{"type": "text", "text": _ERROR_TEXT}], "isError": True}}]), id="json-item"
            ),
            pytest.param(str([{"Text": _ERROR_TEXT}]), id="text-item"),
            pytest.param(str([_ERROR_TEXT]), id="string-list"),
        ],
    )
    def test_failed_write_in_a_wrapped_result_leaves_the_session_blocked(
        self, live_plugin: MemoryPlugin, tool_result: str
    ) -> None:
        self._gate_session(live_plugin)
        self._write_memory(live_plugin, tool_result)
        blocked = self._next_command(live_plugin)
        assert blocked is not None
        assert blocked.block is not None


class TestStopNeedsTaskAfterWideWork:
    @pytest.fixture(autouse=True)
    def _claude_code(self) -> Iterator[None]:
        with patch("cline_hooks.core.protocol._active_protocol", ClaudeCodeProtocol()):
            yield

    @staticmethod
    def _post(plugin: MemoryPlugin, tool_name: str, **parameters: object) -> None:
        plugin.on_hook("PostToolUse", task_id="t1", tool_name=tool_name, parameters=parameters)

    @pytest.mark.parametrize(
        "calls",
        [
            pytest.param([("execute_command", {"command": "git add . && git commit -m x"})], id="commit"),
            pytest.param([("replace_in_file", {"path": "a.py"}), ("replace_in_file", {"path": "b.py"})], id="files"),
            pytest.param([("plan_mode_respond", {})], id="plan"),
            pytest.param([("spawn_agent", {"subagent_type": "general"})], id="delegation"),
            pytest.param([("spawn_agent", {"task": "x", "role": "writer"})], id="fork"),
            pytest.param([("spawn_agent", {"task": "x", "role": "team"})], id="team-fork"),
            pytest.param([("spawn_agent", {"task": "x", "from": "w"})], id="from-fork-no-role"),
            pytest.param([("spawn_agent", {"task": "x", "from": "w", "role": None})], id="from-fork-null-role"),
            pytest.param([("spawn_agent", {"session": "s", "task": "x"})], id="continue-agent"),
            pytest.param([("execute_command", {"command": "git commit -F - <<'EOF'\nit's\nEOF"})], id="heredoc"),
            pytest.param([("execute_command", {"command": "echo a#b; git commit"})], id="hash-in-word"),
            pytest.param([("execute_command", {"command": "# note\ngit commit"})], id="after-comment"),
            pytest.param([("execute_command", {"command": "GIT_EDITOR=true /usr/bin/git commit"})], id="env-path"),
        ],
    )
    def test_wide_work_blocks_stop_once_until_a_task_is_written(
        self, live_plugin: MemoryPlugin, calls: list[tuple[str, dict[str, object]]]
    ) -> None:
        for tool_name, parameters in calls:
            self._post(live_plugin, tool_name, **parameters)
        blocked = live_plugin.on_hook("Stop", task_id="t1")
        assert blocked is not None
        assert "task/" in (blocked.block or "")
        assert live_plugin.on_hook("Stop", task_id="t1") is None

    def test_only_a_real_prompt_rearms_the_gate(self, live_plugin: MemoryPlugin) -> None:
        self._post(live_plugin, "plan_mode_respond")
        assert live_plugin.on_hook("Stop", task_id="t1") is not None
        assert live_plugin.on_hook("Stop", task_id="t1") is None
        self._post(live_plugin, "plan_mode_respond")
        assert live_plugin.on_hook("Stop", task_id="t1") is None
        live_plugin.on_hook("UserPromptSubmit", task_id="t1", message="next change")
        self._post(live_plugin, "plan_mode_respond")
        assert live_plugin.on_hook("Stop", task_id="t1") is not None

    def test_a_passing_stop_rearms_the_gate_without_a_prompt_hook(self, live_plugin: MemoryPlugin) -> None:
        with patch("cline_hooks.core.protocol._active_protocol", AntigravityProtocol()):
            self._post(live_plugin, "plan_mode_respond")
            assert live_plugin.on_hook("Stop", task_id="t1") is not None
            assert live_plugin.on_hook("Stop", task_id="t1") is None
            self._post(live_plugin, "plan_mode_respond")
            assert live_plugin.on_hook("Stop", task_id="t1") is not None

    def test_a_task_write_lets_wide_work_stop(self, live_plugin: MemoryPlugin) -> None:
        self._post(live_plugin, "plan_mode_respond")
        entity = {"name": "task/x", "entityType": "task", "observations": ["x"]}
        self._post(live_plugin, "mcp__memory__create_entities", project="proj", entities=[entity])
        assert live_plugin.on_hook("Stop", task_id="t1") is None

    def test_a_task_write_lets_wide_work_stop_after_a_rewind_past_the_write(self, live_plugin: MemoryPlugin) -> None:
        set_hook_context("t1", "a1", ["a1"])
        self._post(live_plugin, "plan_mode_respond")
        set_hook_context("t1", "a2", ["a1", "a2"])
        entity = {"name": "task/x", "entityType": "task", "observations": ["x"]}
        self._post(live_plugin, "mcp__memory__create_entities", project="proj", entities=[entity])
        set_hook_context("t1", "a3", ["a1", "a3"])
        assert live_plugin.on_hook("Stop", task_id="t1") is None

    def test_wide_work_still_blocks_stop_after_a_rewind_past_it(self, live_plugin: MemoryPlugin) -> None:
        set_hook_context("t1", "a1", ["a1"])
        self._post(live_plugin, "execute_command", command="git commit -m x")
        set_hook_context("t1", "a2", ["a2"])
        blocked = live_plugin.on_hook("Stop", task_id="t1")
        assert blocked is not None
        assert "task/" in (blocked.block or "")

    def test_a_small_fix_stops_without_a_task(self, live_plugin: MemoryPlugin) -> None:
        self._post(live_plugin, "replace_in_file", path="a.py")
        self._post(live_plugin, "execute_command", command="git -P log --grep commit")
        self._post(live_plugin, "spawn_agent", task="x")
        self._post(live_plugin, "spawn_agent", task="x", **{"from": "w", "role": "reader"})
        self._post(live_plugin, "spawn_agent", task="x", role=["writer"])
        assert live_plugin.on_hook("Stop", task_id="t1") is None


class TestRecallTriggers:
    @pytest.fixture(autouse=True)
    def _serve(self, live_server: None, store: Storage, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(server, "_db", store)
        store.entities.create("proj", [{"name": "task/t", "entityType": "task", "observations": ["start"]}])
        self.store = store

    def _trigger(self, content: str, **trigger: str) -> None:
        self.store.observations.add("proj", "task/t", [content], triggers=[trigger])

    @pytest.mark.parametrize(
        "caller",
        [{}, {"agent_id": "sub1"}, {"parent_tool_call_id": "call-1"}],
        ids=["main", "subagent", "nested"],
    )
    def test_a_pattern_blocks_the_first_matching_call_once(
        self, live_plugin: MemoryPlugin, caller: dict[str, str]
    ) -> None:
        self._trigger("Force-pushing main loses others' work.", kind="pattern", value=r"push --force")
        call = {"task_id": "t1", "tool_name": "execute_command", "parameters": {"command": "git push --force"}}

        blocked = live_plugin.on_hook("PreToolUse", **call, **caller)
        assert blocked is not None
        assert blocked.block is not None
        assert "Force-pushing main loses others' work." in blocked.block
        assert live_plugin.on_hook("PreToolUse", **call, **caller) is None

    def test_a_path_injects_on_the_first_read_of_a_matching_file_only(self, live_plugin: MemoryPlugin) -> None:
        self._trigger("The API ops are the hook's only way to the database.", kind="path", value="src/*/api.py")
        call = {"task_id": "t1", "tool_name": "read_file", "parameters": {"path": "/home/me/repo/src/pkg/api.py"}}

        assert live_plugin.on_hook("PreToolUse", **call) is None
        injected = live_plugin.on_hook("PostToolUse", **call, agent_id="sub1")
        assert injected is not None
        assert "The API ops are the hook's only way to the database." in injected.notes[0]
        assert live_plugin.on_hook("PostToolUse", **call, agent_id="sub1") is None

    def test_a_mention_injects_after_a_turn_that_names_it(self, live_plugin: MemoryPlugin, tmp_path: Path) -> None:
        self._trigger("Deploys need the release checklist.", kind="mention", value=r"\bdeploy\b")
        transcript = tmp_path / "transcript.jsonl"
        turn = {"type": "assistant", "message": {"content": [{"type": "text", "text": "Next I will deploy it."}]}}
        transcript.write_text(json.dumps(turn) + "\n")

        with patch("cline_hooks.core.protocol._active_protocol", ClaudeCodeProtocol()):
            injected = live_plugin.on_hook("Stop", task_id="t1", transcript_path=str(transcript))
            repeat = live_plugin.on_hook("Stop", task_id="t1", transcript_path=str(transcript))
        assert injected is not None
        assert "Deploys need the release checklist." in injected.notes[0]
        assert repeat is None

    def _change_repo(self, root: Path) -> Path:
        """Commit `app.py` twice in a git repo at `root`, trigger on the second commit, then amend it."""

        def git(*args: str, stdin: str | None = None) -> str:
            command = [str(shutil.which("git")), "-c", "user.name=t", "-c", "user.email=t@example.com", *args]
            return subprocess.run(command, check=True, cwd=root, input=stdin, capture_output=True, text=True).stdout

        source = root / "app.py"
        git("init")
        source.write_text("one\ntwo\n")
        git("add", "app.py")
        git("commit", "-m", "base")
        source.write_text("one\nTWO\n")
        git("commit", "-am", "fix")
        patch_id = git("patch-id", "--stable", stdin=git("show")).split()[0]
        self._trigger("TWO must stay upper case.", kind="change", value=patch_id)
        git("commit", "--amend", "-m", "fix, rebased")
        return source

    @staticmethod
    def _edit(plugin: MemoryPlugin, source: Path, old: str) -> HookResult | None:
        diff = f"------- SEARCH\n{old}\n=======\nx\n+++++++ REPLACE"
        return plugin.on_hook(
            "PreToolUse", task_id="t1", tool_name="replace_in_file", parameters={"path": str(source), "diff": diff}
        )

    def test_a_change_injects_before_an_edit_of_its_lines_after_a_rebase(
        self, live_plugin: MemoryPlugin, tmp_path: Path
    ) -> None:
        source = self._change_repo(tmp_path)

        assert self._edit(live_plugin, source, "one") is None
        injected = self._edit(live_plugin, source, "TWO")
        assert injected is not None
        assert "TWO must stay upper case." in injected.notes[0]

    def test_a_change_ignores_an_edit_whose_search_text_is_not_in_the_file(
        self, live_plugin: MemoryPlugin, tmp_path: Path
    ) -> None:
        source = self._change_repo(tmp_path)

        assert self._edit(live_plugin, source, "three") is None

    def test_a_change_gives_no_note_for_an_edit_outside_a_git_repo(
        self, live_plugin: MemoryPlugin, tmp_path: Path
    ) -> None:
        self._trigger("Unused.", kind="change", value="0" * 40)
        source = tmp_path / "app.py"
        source.write_text("one\n")

        assert self._edit(live_plugin, source, "one") is None


class TestSurfaceRelevant:
    @pytest.fixture(autouse=True)
    def _serve(self, live_server: None, store: Storage, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(server, "_db", store)
        fillers = [
            {"name": f"task/filler-{index}", "entityType": "task", "observations": ["chore"]} for index in range(20)
        ]
        target = {"name": "task/visualise-rebuild", "entityType": "task", "observations": ["Rebuild the visualiser."]}
        store.entities.create("proj", [*fillers, target])

    def test_a_strong_match_is_noted_once_per_task(self, live_plugin: MemoryPlugin) -> None:
        set_scope("t1", "proj")
        with patch("mcp_memory.hooks.plugin.should_nudge", return_value=False):
            first = live_plugin.on_hook("UserPromptSubmit", task_id="t1", message="visualise rebuild")
            repeat = live_plugin.on_hook("UserPromptSubmit", task_id="t1", message="visualise rebuild")
        assert first is not None
        assert "- `task/visualise-rebuild` (proj): Rebuild the visualiser." in first.notes[0]
        assert repeat is None

    def test_a_blank_message_makes_no_server_call(self) -> None:
        with patch("mcp_memory.hooks.recall.api_client.call") as call:
            assert surface("t1", "  ", ["proj"]) is None
        call.assert_not_called()

    def test_an_unreachable_server_surfaces_nothing(self) -> None:
        with patch("mcp_memory.hooks.recall.api_client.call", side_effect=api_client.ApiError):
            assert surface("t1", "visualise rebuild", ["proj"]) is None


class TestCaptureTurn:
    @pytest.fixture(autouse=True)
    def _claude_code(self) -> Iterator[None]:
        with patch("cline_hooks.core.protocol._active_protocol", ClaudeCodeProtocol()):
            yield

    @staticmethod
    def _transcript(tmp_path: Path, reply: str) -> str:
        path = tmp_path / "transcript.jsonl"
        turn = {"type": "assistant", "message": {"content": [{"type": "text", "text": reply}]}}
        path.write_text(json.dumps(turn) + "\n")
        return str(path)

    def _finish_turn(
        self, plugin: MemoryPlugin, tmp_path: Path, *, prompt: str = "why?", reply: str = "because", **stop: object
    ) -> None:
        set_scope("t1", "proj")
        plugin.on_hook("UserPromptSubmit", task_id="t1", message=prompt)
        plugin.on_hook("Stop", task_id="t1", transcript_path=self._transcript(tmp_path, reply), **stop)

    def test_stop_sends_the_prompt_and_reply(
        self, live_plugin: MemoryPlugin, tmp_path: Path, api: FakeApi, settings: Callable[..., None]
    ) -> None:
        settings(capture_enabled=True)
        api.results["capture-turn"] = {"stored": True}
        self._finish_turn(live_plugin, tmp_path)
        assert ("capture-turn", {"project": "proj", "prompt": "why?", "reply": "because"}) in api.calls

    @pytest.mark.parametrize(
        ("enabled", "prompt", "reply", "stop"),
        [
            pytest.param(False, "why?", "because", {}, id="flag-off"),
            pytest.param(True, "  ", "because", {}, id="empty-prompt"),
            pytest.param(True, "why?", " ", {}, id="empty-reply"),
            pytest.param(True, "why?", "because", {"agent_id": "sub1"}, id="subagent"),
            pytest.param(True, "why?", "because", {"agent_type": "Explore"}, id="exempt"),
        ],
    )
    def test_stop_sends_nothing_for_a_turn_that_is_not_captured(
        self,
        live_plugin: MemoryPlugin,
        tmp_path: Path,
        api: FakeApi,
        settings: Callable[..., None],
        enabled: bool,
        prompt: str,
        reply: str,
        stop: dict[str, str],
    ) -> None:
        settings(capture_enabled=enabled)
        self._finish_turn(live_plugin, tmp_path, prompt=prompt, reply=reply, **stop)
        assert "capture-turn" not in [op for op, _ in api.calls]

    def test_stop_sends_nothing_from_a_dream_session(
        self,
        live_plugin: MemoryPlugin,
        tmp_path: Path,
        api: FakeApi,
        settings: Callable[..., None],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        settings(capture_enabled=True)
        monkeypatch.setenv(DREAM_SESSION_ENV, "1")
        self._finish_turn(live_plugin, tmp_path)
        assert "capture-turn" not in [op for op, _ in api.calls]
