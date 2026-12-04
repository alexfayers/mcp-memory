"""Fixtures shared across the whole test suite."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

from cline_hooks.core import state as hook_state
import pytest
from starlette.testclient import TestClient

from mcp_memory import (
    api_client,
    cli,
    config,
    eval as ranking_eval,
    github_issues,
    server,
)
from mcp_memory.storage import open_writable

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from mcp_memory.storage import Storage


@pytest.fixture(autouse=True)
def _isolate_db_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Point the config-resolved database and its on-disk markers at a per-test directory."""
    monkeypatch.setenv("MCP_MEMORY_DB_PATH", str(tmp_path / "memory.db"))


@pytest.fixture(autouse=True)
def _isolate_tool_dirs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Point the shared root and the XDG homes at a per-test directory, so config and state never leak between tests."""
    monkeypatch.setenv("LLM_PROMPTS_HOME", str(tmp_path / "llm-prompts"))
    for kind in ("CONFIG", "DATA", "STATE", "CACHE"):
        monkeypatch.setenv(f"XDG_{kind}_HOME", str(tmp_path / "xdg" / kind.lower()))


@pytest.fixture
def settings() -> Callable[..., None]:
    """Return a function that writes its keyword arguments to the config file, merged with earlier calls."""
    values: dict[str, Any] = {}

    def write(**updates: Any) -> None:
        values.update(updates)
        path = config.get_config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(f"{key} = {json.dumps(value)}\n" for key, value in values.items()), encoding="utf-8")

    return write


@pytest.fixture(autouse=True)
def _isolate_service_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Point the installed-service files at a per-test directory, so no test reads or stops the real service."""
    for module in (cli, config):
        monkeypatch.setattr(module, "_LAUNCHD_PLIST", tmp_path / "service" / "com.mcp-memory.plist")
        monkeypatch.setattr(module, "_SYSTEMD_UNIT", tmp_path / "service" / "mcp-memory.service")


@pytest.fixture(autouse=True)
def _isolate_gh(monkeypatch: pytest.MonkeyPatch) -> None:
    """Answer every gh call with nothing, so no test reads a real GitHub issue."""
    monkeypatch.setattr(github_issues, "_gh", lambda *_: "")


@pytest.fixture(autouse=True)
def _isolate_hook_context(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Start each test with no hook context and keep its context anchors in a per-test directory."""
    monkeypatch.setattr(hook_state, "_anchors_dir", lambda: tmp_path / "context-anchors")
    monkeypatch.setattr(hook_state, "_context", hook_state._HookContext())


class FakeApi:
    """Stands in for api_client.call: records (op, args) and answers from ``results``; unlisted ops are unreachable."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any] | None]] = []
        self.results: dict[str, Any] = {}

    def __call__(self, op: str, args: dict[str, Any] | None = None, *, timeout: float = 0) -> Any:
        self.calls.append((op, args))
        if op not in self.results:
            raise api_client.ApiError("mcp-memory server is not reachable at test")
        result = self.results[op]
        if isinstance(result, Exception):
            raise result
        return result(args) if callable(result) else result


@pytest.fixture(autouse=True)
def api(monkeypatch: pytest.MonkeyPatch) -> FakeApi:
    """Replace the server call in every test, so none reaches a real server."""
    fake = FakeApi()
    monkeypatch.setattr(api_client, "call", fake)
    return fake


@pytest.fixture
def live_server(monkeypatch: pytest.MonkeyPatch) -> None:
    """Send server calls to the real /api handlers, over the per-test database."""
    monkeypatch.setattr(server, "_db", None)
    ranking_eval.clear_cache()
    client = TestClient(server.build_http_app(server.mcp))

    def call(op: str, args: dict[str, Any] | None = None, *, timeout: float = 0) -> Any:
        response = client.post(f"/api/call/{op}", json=args or {})
        if response.is_error:
            raise api_client.ApiError(response.json()["error"])
        return response.json()

    monkeypatch.setattr(api_client, "call", call)


@pytest.fixture(autouse=True)
def _opt_out_of_telemetry(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep tests from sending real telemetry."""
    monkeypatch.setenv("LLM_PROMPTS_NO_TELEMETRY", "1")


@pytest.fixture
def store(tmp_path: Path) -> Storage:
    """Create a fresh store-backed database for each test."""
    return open_writable(tmp_path / "test.db")
