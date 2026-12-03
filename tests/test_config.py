"""Tests for configuration resolution."""

from __future__ import annotations

from importlib.metadata import entry_points
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from mcp_memory import config
from mcp_memory.tool_paths import tool_dir

if TYPE_CHECKING:
    from collections.abc import Callable


class TestMemoryUrl:
    def test_explicit_url_wins(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("MCP_MEMORY_URL", "http://example:9/mcp")
        assert config.get_memory_url() == "http://example:9/mcp"


class TestApiBase:
    @pytest.mark.parametrize("url", ["http://example:9/mcp", "http://example:9/mcp/", "http://example:9"])
    def test_drops_the_mcp_suffix_from_the_memory_url(self, monkeypatch: pytest.MonkeyPatch, url: str) -> None:
        monkeypatch.setenv("MCP_MEMORY_URL", url)
        assert config.api_base() == "http://example:9"


class TestResolvePort:
    @pytest.mark.parametrize(
        ("env_port", "service_port", "expected"),
        [("7777", "3000", "7777"), (None, "3000", "3000"), (None, None, "8000")],
    )
    def test_prefers_env_then_installed_service_then_default(
        self, monkeypatch: pytest.MonkeyPatch, env_port: str | None, service_port: str | None, expected: str
    ) -> None:
        if env_port:
            monkeypatch.setenv("MCP_MEMORY_PORT", env_port)
        else:
            monkeypatch.delenv("MCP_MEMORY_PORT", raising=False)
        monkeypatch.setattr(config, "detect_service_port", lambda: service_port)
        assert config.resolve_port() == expected


_FILE_SETTINGS = [
    ("get_dream_enabled", "dream_enabled", False, True),
    ("get_dream_idle_seconds", "dream_idle_seconds", 1800.0, 60.0),
    ("get_dream_poll_seconds", "dream_poll_seconds", 300.0, 5.0),
    ("get_dream_timeout", "dream_timeout", 300.0, 10.0),
    ("get_dream_max_votes", "dream_max_votes", 15, 3),
    ("get_dream_heavy_enabled", "dream_heavy_enabled", False, True),
    ("get_dream_heavy_idle_seconds", "dream_heavy_idle_seconds", 5400.0, 60.0),
    ("get_dream_heavy_poll_seconds", "dream_heavy_poll_seconds", 900.0, 5.0),
    ("get_dream_heavy_timeout", "dream_heavy_timeout", 600.0, 30.0),
    ("get_dream_heavy_max_ops", "dream_heavy_max_ops", 10, 2),
    ("get_purge_enabled", "purge_enabled", False, True),
    ("get_purge_grace_days", "purge_grace_days", 30, 7),
    ("get_surfaced_retention_days", "surfaced_retention_days", -1, 7),
    ("get_eval_cache_ttl_seconds", "eval_cache_ttl_seconds", 300, 60),
    ("get_archive_enabled", "archive_enabled", True, False),
    ("get_gc_enabled", "gc_enabled", False, True),
    ("get_strict_policy_enabled", "strict_policy", False, True),
    ("get_no_service", "no_service", False, True),
]


class TestFileSettings:
    @pytest.mark.parametrize(("getter", "key", "default", "value"), _FILE_SETTINGS)
    def test_default_and_file_value(
        self, settings: Callable[..., None], getter: str, key: str, default: object, value: object
    ) -> None:
        assert getattr(config, getter)() == default
        settings(**{key: value})
        assert getattr(config, getter)() == value

    @pytest.mark.parametrize(
        ("getter", "key", "default"),
        [
            ("get_dream_model", "dream_model", "claude-sonnet-5-5"),
            ("get_dream_heavy_model", "dream_heavy_model", "claude-opus-5-5"),
        ],
    )
    def test_model_default_and_file_value(
        self, settings: Callable[..., None], monkeypatch: pytest.MonkeyPatch, getter: str, key: str, default: str
    ) -> None:
        monkeypatch.setattr("llm_prompts.claude_models.resolve_model", lambda name: f"global.anthropic.{name}")
        assert getattr(config, getter)() == f"global.anthropic.{default}"
        settings(**{key: "some-model"})
        assert getattr(config, getter)() == "some-model"


class TestWorkspaceMarkers:
    def test_empty_by_default(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("MCP_MEMORY_WORKSPACE_MARKERS", raising=False)
        assert config.get_workspace_markers() == ()

    def test_parses_comma_separated_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("MCP_MEMORY_WORKSPACE_MARKERS", ".marker, packageInfo")
        assert config.get_workspace_markers() == (".marker", "packageInfo")

    def test_ignores_blank_entries(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("MCP_MEMORY_WORKSPACE_MARKERS", " , .marker ,,")
        assert config.get_workspace_markers() == (".marker",)


class TestDetectServicePort:
    def test_reads_launchd_plist(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        plist = tmp_path / "com.mcp-memory.plist"
        plist.write_text("<key>MCP_MEMORY_PORT</key>\n<string>3000</string>", encoding="utf-8")
        monkeypatch.setattr(config, "_LAUNCHD_PLIST", plist)
        monkeypatch.setattr(config, "_SYSTEMD_UNIT", tmp_path / "absent.service")
        assert config.detect_service_port() == "3000"

    def test_reads_systemd_unit(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        unit = tmp_path / "mcp-memory.service"
        unit.write_text("Environment=MCP_MEMORY_PORT=4200\n", encoding="utf-8")
        monkeypatch.setattr(config, "_LAUNCHD_PLIST", tmp_path / "absent.plist")
        monkeypatch.setattr(config, "_SYSTEMD_UNIT", unit)
        assert config.detect_service_port() == "4200"

    def test_none_when_no_service(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(config, "_LAUNCHD_PLIST", tmp_path / "absent.plist")
        monkeypatch.setattr(config, "_SYSTEMD_UNIT", tmp_path / "absent.service")
        assert config.detect_service_port() is None


class TestSettingsFile:
    def test_config_file_lives_in_the_config_folder(self) -> None:
        assert config.get_config_path() == tool_dir("mcp-memory", "config") / "config.toml"

    def test_reads_a_setting_from_the_file(self, settings: Callable[..., None]) -> None:
        settings(dream_enabled=True, dream_idle_seconds=60)
        assert config.get_dream_enabled() is True
        assert config.get_dream_idle_seconds() == 60.0

    def test_env_wins_over_the_file_for_a_kept_env_setting(
        self, settings: Callable[..., None], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        settings(backup_enabled=True, port=7000)
        monkeypatch.setenv("MCP_MEMORY_BACKUP_ENABLED", "false")
        monkeypatch.setenv("MCP_MEMORY_PORT", "7001")
        assert config.get_backup_enabled() is False
        assert config.resolve_port() == "7001"

    def test_file_wins_over_the_installed_service_port(
        self, settings: Callable[..., None], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("MCP_MEMORY_PORT", raising=False)
        monkeypatch.setattr(config, "detect_service_port", lambda: "3000")
        settings(port=7000)
        assert config.resolve_port() == "7000"

    @pytest.mark.parametrize(
        ("name", "getter"), [("MCP_DREAM_ENABLED", "get_dream_enabled"), ("MCP_MEMORY_GC_ENABLED", "get_gc_enabled")]
    )
    def test_ignores_a_removed_env_setting(self, name: str, getter: str, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv(name, "true")
        assert getattr(config, getter)() is False

    def test_names_removed_env_settings_that_are_still_set(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("MCP_DREAM_ENABLED", "true")
        monkeypatch.setenv("MCP_MEMORY_GC_ENABLED", "true")
        monkeypatch.setenv("MCP_MEMORY_PORT", "7001")
        assert config.unread_env_names() == ["MCP_DREAM_ENABLED", "MCP_MEMORY_GC_ENABLED"]

    def test_schema_lists_every_setting(self) -> None:
        properties = config.Settings.model_json_schema()["properties"]
        assert {"db_path", "port", "dream_enabled", "workspace_markers"} <= properties.keys()
        assert properties["dream_enabled"]["default"] is False

    def test_exports_its_config_file_and_schema_to_llm_prompts_without_creating_the_file(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        monkeypatch.delenv("LLM_PROMPTS_HOME")
        monkeypatch.setenv("XDG_CONFIG_HOME", "relative-config")
        monkeypatch.chdir(tmp_path)
        (entry,) = entry_points(group="llm_prompts.settings", name="mcp-memory")
        exported = entry.load()()
        assert exported == {
            "config_file": str(tmp_path / "relative-config" / "mcp-memory" / "config.toml"),
            "schema": config.Settings.model_json_schema(),
        }
        assert not (tmp_path / "relative-config").exists()


class TestStatePaths:
    def test_new_path_in_the_state_folder(self) -> None:
        assert config.get_state_path("dream-status.json") == tool_dir("mcp-memory", "state") / "dream-status.json"

    def test_falls_back_to_the_old_path_beside_the_database(self) -> None:
        old = config.get_data_dir() / "dream-status.json"
        old.parent.mkdir(parents=True, exist_ok=True)
        old.write_text("{}", encoding="utf-8")
        assert config.get_state_path("dream-status.json") == old

    def test_migrate_copies_state_and_dream_agent_and_keeps_the_old_files(self, tmp_path: Path) -> None:
        old_state = config.get_data_dir() / "last-activity.json"
        old_state.parent.mkdir(parents=True, exist_ok=True)
        old_state.write_text('{"a": 1}', encoding="utf-8")
        old_agent = tmp_path / "xdg" / "config" / "mcp-memory" / "dream-agent"
        old_agent.mkdir(parents=True)
        (old_agent / "settings.json").write_text("{}", encoding="utf-8")
        config.migrate_paths()
        assert (tool_dir("mcp-memory", "state") / "last-activity.json").read_text(encoding="utf-8") == '{"a": 1}'
        assert (tool_dir("mcp-memory", "config") / "dream-agent" / "settings.json").exists()
        assert old_state.exists()
        assert (old_agent / "settings.json").exists()

    def test_dream_agent_dir_falls_back_to_the_old_path(self, tmp_path: Path) -> None:
        old_agent = tmp_path / "xdg" / "config" / "mcp-memory" / "dream-agent"
        old_agent.mkdir(parents=True)
        assert config.get_dream_agent_dir() == old_agent


class TestAdoptEnvSettings:
    def test_writes_removed_env_settings_to_the_file(self) -> None:
        adopted = config.adopt_env_settings({
            "MCP_DREAM_ENABLED": "true",
            "MCP_DREAM_PI_EXTENSIONS": "a, b",
            "MCP_MEMORY_GC_ENABLED": "1",
            "HOME": "/x",
        })
        assert adopted == ["MCP_DREAM_ENABLED", "MCP_DREAM_PI_EXTENSIONS", "MCP_MEMORY_GC_ENABLED"]
        assert config.get_dream_enabled() is True
        assert config.get_gc_enabled() is True
        assert config.load_settings().dream_pi_extensions == ["a", "b"]

    def test_keeps_a_setting_already_in_the_file(self, settings: Callable[..., None]) -> None:
        settings(dream_enabled=False)
        assert config.adopt_env_settings({"MCP_DREAM_ENABLED": "true", "MCP_DREAM_TIMEOUT": "9"}) == [
            "MCP_DREAM_TIMEOUT"
        ]
        assert config.get_dream_enabled() is False
        assert config.get_dream_timeout() == 9.0

    def test_skips_env_settings_and_invalid_values(self) -> None:
        assert config.adopt_env_settings({"MCP_MEMORY_PORT": "1", "MCP_DREAM_TIMEOUT": "soon"}) == []
        assert not config.get_config_path().exists()
