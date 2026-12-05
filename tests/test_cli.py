"""Tests for CLI service-spec rendering and install targets."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from datetime import UTC, datetime
import functools
from importlib.metadata import version
import io
import json
import os
from pathlib import Path
import socket
from types import SimpleNamespace

import pytest

from mcp_memory import backup, cli, config, dream
from mcp_memory.storage import open_writable


def _eval_since_help() -> str:
    """Return the rendered help text of `mcp-memory utils eval --since`."""
    utils = cli._build_parser()._subparsers._group_actions[0].choices["utils"]  # type: ignore[union-attr]
    action = next(
        a for a in utils._subparsers._group_actions[0].choices["eval"]._actions if "--since" in a.option_strings
    )
    return str(action.help)


class TestVersion:
    def test_prints_the_installed_version(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        monkeypatch.setattr(cli.sys, "argv", ["mcp-memory", "--version"])

        with pytest.raises(SystemExit) as exc:
            cli.main()

        assert exc.value.code == 0
        assert capsys.readouterr().out == f"mcp-memory {version('mcp-memory')}\n"


class TestUtilsGroup:
    @pytest.mark.parametrize("name", ["migrate-db", "audit", "eval", "metrics"])
    def test_maintenance_commands_live_under_utils_only(self, name: str) -> None:
        parser = cli._build_parser()
        with pytest.raises(SystemExit):
            parser.parse_args([name])
        assert parser.parse_args(["utils", name, *(["--all-projects"] if name == "audit" else [])]).command == "utils"


class TestEmbed:
    def test_embeds_entities_of_the_local_database(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        from mcp_memory import semantic
        from mcp_memory.storage import open_writable

        db_path = tmp_path / "memory.db"
        db = open_writable(db_path)
        db.entities.create("p", [{"name": "Broker", "entityType": "note", "observations": ["kafka"]}])
        db.connection.close()
        monkeypatch.setattr(cli, "get_db_path", lambda: db_path)
        monkeypatch.setattr(semantic, "fastembed_embedder", lambda _model: lambda texts: [[1.0, 0.0]] * len(texts))

        cli._cmd_embed(cli._build_parser().parse_args(["embed", "--model", "m"]))

        assert capsys.readouterr().out == "Embedded 1 entities with m\n"


class TestEvalSinceHelp:
    def test_describes_unlimited_retention_without_a_negative_day_count(
        self, settings: Callable[..., None], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        settings(surfaced_retention_days=-1)
        assert "-1 days" not in _eval_since_help()

    def test_names_the_window_when_retention_is_finite(
        self, settings: Callable[..., None], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        settings(surfaced_retention_days=30)
        assert "~30 days" in _eval_since_help()


class TestSetupServiceDispatch:
    def test_uses_memory_spec(self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(cli, "_LAUNCHD_PLIST", tmp_path / "absent.plist")
        monkeypatch.setattr(cli, "_SYSTEMD_UNIT", tmp_path / "absent.service")
        captured: dict[str, cli._ServiceSpec] = {}
        monkeypatch.setattr(cli, "_setup_service_from_spec", lambda spec: captured.update(spec=spec))
        monkeypatch.setattr(cli, "_remove_legacy_agent_service", lambda: None)
        cli._cmd_setup_service(argparse.Namespace(port="3000", db_path="/x/m.db"))
        assert captured["spec"].binary_name == "mcp-memory"
        assert captured["spec"].port == "3000"

    def test_keeps_installed_service_port_by_default(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("MCP_MEMORY_PORT", raising=False)
        monkeypatch.setattr(config, "detect_service_port", lambda: "3000")
        assert cli._build_parser().parse_args(["setup-service"]).port == "3000"


class TestNoService:
    @pytest.fixture(autouse=True, params=["file", "shell"])
    def _installed(
        self,
        tmp_path: cli.Path,
        monkeypatch: pytest.MonkeyPatch,
        request: pytest.FixtureRequest,
        settings: Callable[..., None],
    ) -> None:
        for name in ("_LAUNCHD_PLIST", "_SYSTEMD_UNIT", "_LEGACY_AGENT_PLIST", "_LEGACY_AGENT_UNIT"):
            path = tmp_path / name
            path.write_text("[Service]\nEnvironment=MCP_DREAM_ENABLED=true\n")
            monkeypatch.setattr(cli, name, path)
        if request.param == "file":
            settings(no_service=True)
        else:
            monkeypatch.setenv("MCP_MEMORY_NO_SERVICE", "1")
        monkeypatch.setattr(cli.subprocess, "run", lambda cmd, **_kw: pytest.fail(f"ran {cmd}"))

    @pytest.mark.parametrize("system", ["Darwin", "Linux"])
    def test_setup_service_is_a_noop(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], system: str
    ) -> None:
        monkeypatch.setattr(cli.platform, "system", lambda: system)
        monkeypatch.setattr(cli.sys, "argv", ["mcp-memory", "setup-service"])

        cli.main()

        assert "no_service" in capsys.readouterr().err
        assert cli._LEGACY_AGENT_PLIST.exists()
        assert cli._LEGACY_AGENT_UNIT.exists()

    @pytest.mark.parametrize("system", ["Darwin", "Linux"])
    def test_install_keeps_the_retired_service(self, monkeypatch: pytest.MonkeyPatch, system: str) -> None:
        monkeypatch.setattr(cli.platform, "system", lambda: system)
        monkeypatch.setattr(cli, "_cmd_install_pi", lambda: None)
        monkeypatch.setattr(cli.sys, "argv", ["mcp-memory", "install", "pi"])

        cli.main()

        assert cli._LEGACY_AGENT_PLIST.exists()
        assert cli._LEGACY_AGENT_UNIT.exists()


class TestSetupServiceKeepsInstalledEnv:
    @pytest.fixture(autouse=True)
    def _isolate(self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch) -> None:
        for name in [k for k in os.environ if k in cli._TELEMETRY_OPT_OUT_ENV]:
            monkeypatch.delenv(name)
        monkeypatch.setattr(cli, "_LAUNCHD_PLIST", tmp_path / "com.mcp-memory.plist")
        monkeypatch.setattr(cli, "_SYSTEMD_UNIT", tmp_path / "mcp-memory.service")
        monkeypatch.setattr(cli, "_LEGACY_AGENT_PLIST", tmp_path / "com.memory-agent.plist")
        monkeypatch.setattr(cli, "_LEGACY_AGENT_UNIT", tmp_path / "memory-agent.service")
        monkeypatch.setattr(cli, "_remove_legacy_agent_service", lambda: None)

    def _setup(
        self, monkeypatch: pytest.MonkeyPatch, system: str, installed: dict[str, str] | None = None
    ) -> cli._ServiceSpec:
        """Run setup-service against an installed main service holding `installed` env; return the spec it builds."""
        monkeypatch.setattr(cli.platform, "system", lambda: system)
        if installed is not None:
            darwin = system == "Darwin"
            path = cli._LAUNCHD_PLIST if darwin else cli._SYSTEMD_UNIT
            render = cli._render_plist if darwin else functools.partial(cli._render_systemd, user="u")
            path.write_text(render(_agent_spec(installed), binary="/bin/mcp-memory"))
        captured: dict[str, cli._ServiceSpec] = {}
        monkeypatch.setattr(cli, "_setup_service_from_spec", lambda spec: captured.update(spec=spec))
        cli._cmd_setup_service(argparse.Namespace(port="3000", db_path="/x/m.db"))
        return captured["spec"]

    @pytest.mark.parametrize("system", ["Darwin", "Linux"])
    def test_moves_installed_and_shell_settings_to_the_config_file_and_is_idempotent(
        self, monkeypatch: pytest.MonkeyPatch, system: str
    ) -> None:
        installed = {"MCP_DREAM_ENABLED": "true", "MCP_DREAM_IDLE_SECONDS": "60", "MCP_AGENT_PORT": "1"}
        monkeypatch.setenv("MCP_DREAM_IDLE_SECONDS", "900")

        spec = self._setup(monkeypatch, system, installed)

        assert not [k for k in spec.env if k.startswith(("MCP_DREAM_", "MCP_AGENT_"))]
        assert config.get_dream_enabled() is True
        assert config.get_dream_idle_seconds() == 900.0

        render = cli._render_plist if system == "Darwin" else functools.partial(cli._render_systemd, user="u")
        (cli._LAUNCHD_PLIST if system == "Darwin" else cli._SYSTEMD_UNIT).write_text(render(spec, binary="/bin/m"))
        assert self._setup(monkeypatch, system).env == spec.env

    @pytest.mark.parametrize("system", ["Darwin", "Linux"])
    def test_keeps_installed_telemetry_opt_out_unless_the_shell_sets_it(
        self, monkeypatch: pytest.MonkeyPatch, system: str
    ) -> None:
        installed = {"DO_NOT_TRACK": "1", "LLM_PROMPTS_NO_TELEMETRY": "1"}
        monkeypatch.setenv("LLM_PROMPTS_NO_TELEMETRY", "0")

        spec = self._setup(monkeypatch, system, installed)

        assert {k: v for k, v in spec.env.items() if k in installed} == {
            "DO_NOT_TRACK": "1",
            "LLM_PROMPTS_NO_TELEMETRY": "0",
        }

    def test_reads_quoted_systemd_assignments(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self._setup(monkeypatch, "Linux")
        cli._SYSTEMD_UNIT.write_text(
            "[Service]\nEnvironment=\"DO_NOT_TRACK=1\"\nEnvironment='MCP_DREAM_ENABLED=true'\n"
        )

        spec = self._setup(monkeypatch, "Linux")

        assert spec.env["DO_NOT_TRACK"] == "1"
        assert config.get_dream_enabled() is True

    def test_reads_multi_assignment_systemd_lines(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self._setup(monkeypatch, "Linux")
        assignments = '"PATH=/usr/bin" "DO_NOT_TRACK=1" LLM_PROMPTS_NO_TELEMETRY=1 \'MCP_DREAM_IDLE_SECONDS=60\''
        cli._SYSTEMD_UNIT.write_text(f"[Service]\nEnvironment={assignments}\n")

        spec = self._setup(monkeypatch, "Linux")

        assert {k: v for k, v in spec.env.items() if k.startswith(("DO_", "LLM_"))} == {
            "DO_NOT_TRACK": "1",
            "LLM_PROMPTS_NO_TELEMETRY": "1",
        }
        assert config.get_dream_idle_seconds() == 60.0
        assert spec.env.get("PATH") != "/usr/bin"

    def test_keeps_kept_env_from_continued_systemd_lines(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self._setup(monkeypatch, "Linux")
        lines = ["[Service]", 'Environment="PATH=/usr/bin" \\', "# note", "  ; note", '  "DO_NOT_TRACK=1"']
        cli._SYSTEMD_UNIT.write_text("\n".join(lines) + "\n")

        assert self._setup(monkeypatch, "Linux").env["DO_NOT_TRACK"] == "1"

    def test_keeps_kept_env_from_indented_systemd_lines_with_spaces_around_equals(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self._setup(monkeypatch, "Linux")
        cli._SYSTEMD_UNIT.write_text('[Service]\n  Environment = "DO_NOT_TRACK=1"\n')

        assert self._setup(monkeypatch, "Linux").env["DO_NOT_TRACK"] == "1"

    def test_skips_malformed_systemd_environment_lines(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self._setup(monkeypatch, "Linux")
        cli._SYSTEMD_UNIT.write_text('[Service]\nEnvironment="DO_NOT_TRACK=1\nEnvironment=MCP_DREAM_ENABLED=true\n')

        spec = self._setup(monkeypatch, "Linux")

        assert config.get_dream_enabled() is True
        assert "DO_NOT_TRACK" not in spec.env

    @pytest.mark.parametrize("system", ["Darwin", "Linux"])
    @pytest.mark.parametrize("installed", [None, {}, {"MCP_AGENT_PORT": "1"}], ids=["absent", "no-env", "non-dream"])
    def test_writes_no_config_file_where_no_setting_was_installed_or_set(
        self, monkeypatch: pytest.MonkeyPatch, system: str, installed: dict[str, str] | None
    ) -> None:
        spec = self._setup(monkeypatch, system, installed)

        assert not [k for k in spec.env if k.startswith("MCP_DREAM_")]
        assert not config.get_config_path().exists()


def _agent_spec(env: dict[str, str]) -> cli._ServiceSpec:
    """Service spec shaped like the retired memory-agent service."""
    return cli._ServiceSpec(
        name="memory-agent",
        binary_name="memory-agent",
        label="com.memory-agent",
        description="memory-agent recall server",
        port="8001",
        env=env,
        log_path=cli.Path("/tmp/memory-agent.log"),
        plist_path=cli.Path("/tmp/com.memory-agent.plist"),
        systemd_unit=cli.Path("/tmp/memory-agent.service"),
    )


class TestRemoveLegacyAgentService:
    def test_launchd_job_is_booted_out_and_plist_deleted(
        self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        plist = tmp_path / "com.memory-agent.plist"
        plist.write_text("<plist/>")
        monkeypatch.setattr(cli, "_LEGACY_AGENT_PLIST", plist)
        monkeypatch.setattr(cli.platform, "system", lambda: "Darwin")
        calls: list[list[str]] = []
        monkeypatch.setattr(cli.subprocess, "run", lambda cmd, **_kw: calls.append(cmd))

        cli._remove_legacy_agent_service()

        assert not plist.exists()
        assert any(c[:2] == ["launchctl", "bootout"] and c[-1] == str(plist) for c in calls)

    def test_systemd_unit_is_disabled_and_deleted(self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch) -> None:
        unit = tmp_path / "memory-agent.service"
        unit.write_text("[Unit]")
        monkeypatch.setattr(cli, "_LEGACY_AGENT_UNIT", unit)
        monkeypatch.setattr(cli.platform, "system", lambda: "Linux")
        calls: list[list[str]] = []
        monkeypatch.setattr(cli.subprocess, "run", lambda cmd, **_kw: calls.append(cmd))

        cli._remove_legacy_agent_service()

        assert ["sudo", "systemctl", "disable", "--now", "memory-agent.service"] in calls
        assert ["sudo", "rm", str(unit)] in calls

    def test_does_nothing_when_no_legacy_service_is_installed(
        self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(cli, "_LEGACY_AGENT_PLIST", tmp_path / "missing.plist")
        monkeypatch.setattr(cli, "_LEGACY_AGENT_UNIT", tmp_path / "missing.service")
        calls: list[list[str]] = []
        monkeypatch.setattr(cli.subprocess, "run", lambda cmd, **_kw: calls.append(cmd))

        cli._remove_legacy_agent_service()

        assert calls == []


class TestRetiredAgentDreamEnvMigration:
    @pytest.mark.parametrize("system", ["Darwin", "Linux"])
    def test_moves_dream_env_to_the_config_file_below_the_installed_service_and_leaves_the_service(
        self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch, system: str
    ) -> None:
        darwin = system == "Darwin"
        legacy = tmp_path / ("com.memory-agent.plist" if darwin else "memory-agent.service")
        main = tmp_path / ("com.mcp-memory.plist" if darwin else "mcp-memory.service")
        render = cli._render_plist if darwin else functools.partial(cli._render_systemd, user="u")
        legacy_env = {"MCP_DREAM_ENABLED": "true", "MCP_DREAM_IDLE_SECONDS": "5"}
        legacy.write_text(render(_agent_spec(legacy_env), binary="/bin/memory-agent"))
        main.write_text(render(_agent_spec({"MCP_DREAM_IDLE_SECONDS": "60"}), binary="/bin/mcp-memory"))
        before = main.read_bytes()
        monkeypatch.setattr(cli, "_LEGACY_AGENT_PLIST" if darwin else "_LEGACY_AGENT_UNIT", legacy)
        monkeypatch.setattr(cli, "_LAUNCHD_PLIST" if darwin else "_SYSTEMD_UNIT", main)
        monkeypatch.setattr(cli.platform, "system", lambda: system)

        cli._adopt_env_settings()

        assert main.read_bytes() == before
        assert config.get_dream_enabled() is True
        assert config.get_dream_idle_seconds() == 60.0

    @pytest.mark.parametrize("system", ["Darwin", "Linux"])
    @pytest.mark.parametrize("legacy_env", [{}, {"MCP_AGENT_PORT": "8001"}], ids=["no-env", "non-dream-env"])
    def test_retired_service_without_dream_env_leaves_dreaming_off(
        self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch, system: str, legacy_env: dict[str, str]
    ) -> None:
        darwin = system == "Darwin"
        legacy = tmp_path / ("com.memory-agent.plist" if darwin else "memory-agent.service")
        main = tmp_path / ("com.mcp-memory.plist" if darwin else "mcp-memory.service")
        render = cli._render_plist if darwin else functools.partial(cli._render_systemd, user="u")
        legacy.write_text(render(_agent_spec(legacy_env), binary="/bin/memory-agent"))
        main.write_text(render(cli._memory_spec("3000", tmp_path / "m.db"), binary="/bin/mcp-memory"))
        before = main.read_bytes()
        monkeypatch.setattr(cli, "_LEGACY_AGENT_PLIST" if darwin else "_LEGACY_AGENT_UNIT", legacy)
        monkeypatch.setattr(cli, "_LAUNCHD_PLIST" if darwin else "_SYSTEMD_UNIT", main)
        monkeypatch.setattr(cli.platform, "system", lambda: system)
        calls: list[list[str]] = []
        monkeypatch.setattr(cli.subprocess, "run", lambda cmd, **_kw: calls.append(cmd))

        cli._adopt_env_settings()
        cli._remove_legacy_agent_service()

        assert main.read_bytes() == before
        assert not any({"bootstrap", "kickstart", "tee", "restart"} & set(c) for c in calls)
        assert not any(str(main) in c or "com.mcp-memory" in " ".join(c) or "mcp-memory.service" in c for c in calls)
        assert not config.get_dream_enabled()
        assert not config.get_dream_heavy_enabled()
        assert dream._enabled_tiers() == []


class TestRegisterClaudeCodeServer:
    def test_adds_server_and_allow_rule(self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(cli.Path, "home", classmethod(lambda _cls: tmp_path))
        (tmp_path / ".claude").mkdir()
        calls: list[list[str]] = []

        def fake_run(cmd: list[str], **_kw: object) -> object:
            calls.append(cmd)
            return type("R", (), {"returncode": 1, "stdout": ""})()

        monkeypatch.setattr(cli.subprocess, "run", fake_run)
        cli._register_claude_code_server("/usr/bin/claude", "memory", "http://localhost:8000/mcp")

        allow = json.loads((tmp_path / ".claude" / "settings.json").read_text())
        assert "mcp__memory__*" in allow["permissions"]["allow"]
        assert any("add" in c for c in calls)


class TestRegisterCodexServer:
    def test_adds_server_when_missing(self, monkeypatch: pytest.MonkeyPatch) -> None:
        calls: list[list[str]] = []

        def fake_run(cmd: list[str], **_kw: object) -> object:
            calls.append(cmd)
            return type("R", (), {"returncode": 1, "stdout": ""})()

        monkeypatch.setattr(cli.subprocess, "run", fake_run)
        cli._register_codex_server("/usr/bin/codex", "memory", "http://127.0.0.1:8000/mcp")

        assert any("add" in c for c in calls)

    def test_skips_add_when_already_registered(self, monkeypatch: pytest.MonkeyPatch) -> None:
        calls: list[list[str]] = []

        def fake_run(cmd: list[str], **_kw: object) -> object:
            calls.append(cmd)
            return type("R", (), {"returncode": 0, "stdout": ""})()

        monkeypatch.setattr(cli.subprocess, "run", fake_run)
        cli._register_codex_server("/usr/bin/codex", "memory", "http://127.0.0.1:8000/mcp")

        assert not any("add" in c for c in calls)


class TestTeardown:
    @pytest.fixture(autouse=True)
    def _isolate(self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(cli.Path, "home", classmethod(lambda _cls: tmp_path))
        monkeypatch.setenv("PI_CODING_AGENT_DIR", str(tmp_path / "pi"))
        monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
        monkeypatch.delenv("OPENCODE_CONFIG_DIR", raising=False)
        monkeypatch.delenv("WSL_DISTRO_NAME", raising=False)
        monkeypatch.setattr(cli, "_LAUNCHD_PLIST", tmp_path / "com.mcp-memory.plist")
        monkeypatch.setattr(cli, "_SYSTEMD_UNIT", tmp_path / "mcp-memory.service")
        monkeypatch.setattr(cli.platform, "system", lambda: "Linux")
        monkeypatch.setattr(cli.shutil, "which", lambda _name: None)
        self.calls: list[list[str]] = []
        monkeypatch.setattr(cli.subprocess, "run", lambda cmd, **_kw: self.calls.append(cmd))

    def _teardown(self, *argv: str) -> None:
        cli._cmd_teardown(cli._build_parser().parse_args(["teardown", *argv]))

    def test_nothing_installed_exits_cleanly(self, capsys: pytest.CaptureFixture[str]) -> None:
        self._teardown()

        assert capsys.readouterr().out == "Nothing to tear down.\n"
        assert self.calls == []

    def test_systemd_unit_is_disabled_and_deleted_and_data_kept(self, tmp_path: cli.Path) -> None:
        (tmp_path / "mcp-memory.service").write_text("[Unit]")
        db = tmp_path / "memory.db"
        db.write_text("data")

        self._teardown()

        assert ["sudo", "systemctl", "disable", "mcp-memory.service"] in self.calls
        assert ["sudo", "rm", str(tmp_path / "mcp-memory.service")] in self.calls
        assert db.read_text() == "data"

    def test_launchd_job_is_booted_out_and_plist_deleted(
        self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        plist = tmp_path / "com.mcp-memory.plist"
        plist.write_text("<plist/>")
        monkeypatch.setattr(cli.platform, "system", lambda: "Darwin")

        self._teardown()

        assert not plist.exists()
        assert any(c[:2] == ["launchctl", "bootout"] and c[-1] == str(plist) for c in self.calls)

    def _fake_agent_clis(self, monkeypatch: pytest.MonkeyPatch, url: str, remove_code: int = 0) -> None:
        monkeypatch.setattr(cli.shutil, "which", lambda name: f"/bin/{name}")

        def fake_run(cmd: list[str], **_kw: object) -> object:
            self.calls.append(cmd)
            if cmd[2] == "get":
                return SimpleNamespace(returncode=0 if cmd[-1] == "memory" else 1, stdout=f"  URL: {url}\n")
            return SimpleNamespace(returncode=remove_code, stdout="")

        monkeypatch.setattr(cli.subprocess, "run", fake_run)

    def _claude_settings(self, tmp_path: cli.Path, content: str | None = None) -> cli.Path:
        settings = tmp_path / ".claude" / "settings.json"
        settings.parent.mkdir()
        settings.write_text(content or json.dumps({"permissions": {"allow": ["mcp__memory__*", "Bash(ls)"]}}))
        return settings

    def _allow(self, settings: cli.Path) -> list[str]:
        return json.loads(settings.read_text())["permissions"]["allow"]

    def test_claude_code_and_codex_servers_are_removed(
        self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        settings = self._claude_settings(tmp_path)
        self._fake_agent_clis(monkeypatch, "http://127.0.0.1:3000/mcp")

        self._teardown()

        assert ["/bin/claude", "mcp", "remove", "--scope", "user", "memory"] in self.calls
        assert ["/bin/codex", "mcp", "remove", "memory"] in self.calls
        assert self._allow(settings) == ["Bash(ls)"]

    def test_foreign_claude_code_and_codex_servers_are_kept(
        self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        settings = self._claude_settings(tmp_path)
        self._fake_agent_clis(monkeypatch, "https://example.com/mcp")

        self._teardown()

        assert not any("remove" in c for c in self.calls)
        assert self._allow(settings) == ["mcp__memory__*", "Bash(ls)"]

    def test_a_failed_remove_is_not_reported(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        self._fake_agent_clis(monkeypatch, "http://localhost:3000/mcp", remove_code=1)

        self._teardown()

        assert "Removed" not in capsys.readouterr().out

    def test_allow_rule_is_removed_without_claude_on_path(self, tmp_path: cli.Path) -> None:
        settings = self._claude_settings(tmp_path)

        self._teardown()

        assert self._allow(settings) == ["Bash(ls)"]

    @pytest.mark.parametrize("own", [True, False], ids=["own", "foreign"])
    def test_memory_entries_are_removed_from_json_configs(self, tmp_path: cli.Path, own: bool) -> None:
        url = "http://localhost:3000/mcp" if own else "https://example.com/mcp"
        configs = {
            tmp_path / ".gemini" / "config" / "mcp_config.json": ("mcpServers", {"serverUrl": url, "disabled": False}),
            tmp_path / "pi" / "mcp.json": ("mcpServers", {"url": url}),
            tmp_path / ".config" / "Code" / "User" / "mcp.json": ("servers", {"url": url}),
        }
        for path, (key, entry) in configs.items():
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({key: {"memory": entry, "other": {}}}))
        kiro = tmp_path / "agent.json"
        agent = {
            "mcpServers": {"memory": {"url": url}, "other": {}},
            "allowedTools": ["@memory", "@other"],
            "tools": ["*"],
        }
        kiro.write_text(json.dumps(agent))

        self._teardown("--kiro-agent-config", str(kiro))

        for path, (key, entry) in configs.items():
            assert json.loads(path.read_text()) == {key: {"other": {}} if own else {"memory": entry, "other": {}}}
        kept = {"mcpServers": {"other": {}}, "allowedTools": ["@other"], "tools": ["*"]}
        assert json.loads(kiro.read_text()) == (kept if own else agent)

    @pytest.mark.parametrize("own", [True, False], ids=["own", "foreign"])
    def test_memory_entry_is_removed_from_opencode(self, tmp_path: cli.Path, own: bool) -> None:
        entry = {"type": "remote", "url": "http://localhost:3000/mcp" if own else "https://example.com/mcp"}
        config = tmp_path / ".config" / "opencode" / "opencode.json"
        config.parent.mkdir(parents=True)
        config.write_text(json.dumps({"mcp": {"servers": {"memory": entry, "other": {}}}}))

        self._teardown()

        servers = {"other": {}} if own else {"memory": entry, "other": {}}
        assert json.loads(config.read_text()) == {"mcp": {"servers": servers}}

    def _json_config(self, path: cli.Path, key: str) -> cli.Path:
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({key: {"memory": {"url": "http://localhost:3000/mcp"}}}))
        return path

    def test_agent_flag_limits_teardown_to_the_named_agents(self, tmp_path: cli.Path) -> None:
        pi = self._json_config(tmp_path / "pi" / "mcp.json", "mcpServers")
        copilot = self._json_config(tmp_path / ".config" / "Code" / "User" / "mcp.json", "servers")
        antigravity = self._json_config(tmp_path / ".gemini" / "config" / "mcp_config.json", "mcpServers")
        settings = self._claude_settings(tmp_path)

        self._teardown("--agent", "pi", "--agent", "copilot")

        assert json.loads(pi.read_text()) == {"mcpServers": {}}
        assert json.loads(copilot.read_text()) == {"servers": {}}
        assert "memory" in json.loads(antigravity.read_text())["mcpServers"]
        assert self._allow(settings) == ["mcp__memory__*", "Bash(ls)"]

    def test_keep_service_leaves_the_service_installed(self, tmp_path: cli.Path) -> None:
        unit = tmp_path / "mcp-memory.service"
        unit.write_text("[Unit]")
        pi = self._json_config(tmp_path / "pi" / "mcp.json", "mcpServers")

        self._teardown("--keep-service")

        assert self.calls == []
        assert unit.exists()
        assert json.loads(pi.read_text()) == {"mcpServers": {}}

    def test_kiro_agent_config_is_repeatable(self, tmp_path: cli.Path) -> None:
        kiros = [self._json_config(tmp_path / name / "agent.json", "mcpServers") for name in ("a", "b")]

        self._teardown(*(arg for kiro in kiros for arg in ("--kiro-agent-config", str(kiro))))

        for kiro in kiros:
            assert json.loads(kiro.read_text()) == {"mcpServers": {}}

    @pytest.mark.parametrize(
        ("argv", "warning"),
        [
            (("--agent", "kiro"), "--agent kiro needs --kiro-agent-config"),
            (("--agent", "pi", "--kiro-agent-config", "agent.json"), "--kiro-agent-config is ignored"),
        ],
        ids=["kiro-without-config", "config-without-kiro"],
    )
    def test_an_unused_kiro_option_is_warned_about(
        self, argv: tuple[str, ...], warning: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        self._teardown(*argv)

        assert warning in capsys.readouterr().err

    def test_a_malformed_config_is_skipped_with_a_warning(
        self, tmp_path: cli.Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        settings = self._claude_settings(tmp_path, "{")
        pi = tmp_path / "pi" / "mcp.json"
        pi.parent.mkdir()
        pi.write_text("[]")
        copilot = tmp_path / ".config" / "Code" / "User" / "mcp.json"
        copilot.parent.mkdir(parents=True)
        copilot.write_text(json.dumps({"servers": {"memory": {"url": "http://localhost:3000/mcp"}}}))

        with pytest.raises(SystemExit) as exit_info:
            self._teardown()

        assert exit_info.value.code == 1
        err = capsys.readouterr().err
        assert str(settings) in err
        assert str(pi) in err
        assert json.loads(copilot.read_text()) == {"servers": {}}


class TestRegisterPiServer:
    def test_adds_url_only_servers(self, tmp_path: cli.Path) -> None:
        mcp_path = tmp_path / "agent" / "mcp.json"
        cli._register_mcp_server(mcp_path, ("mcpServers",), "memory", {"url": "http://localhost:8000/mcp"}, "Pi")

        data = json.loads(mcp_path.read_text(encoding="utf-8"))
        assert data["mcpServers"]["memory"] == {"url": "http://localhost:8000/mcp"}

    def test_migration_drops_only_adapter_keys(self, tmp_path: cli.Path) -> None:
        mcp_path = tmp_path / "mcp.json"
        legacy = {
            "url": "http://custom/mcp",
            "headers": {"X": "1"},
            "directTools": True,
            "toolPrefix": "mcp",
            "extra": 1,
        }
        mcp_path.write_text(json.dumps({"mcpServers": {"memory": legacy}}), encoding="utf-8")

        cli._register_mcp_server(mcp_path, ("mcpServers",), "memory", {"url": "http://localhost:8000/mcp"}, "Pi")
        data = json.loads(mcp_path.read_text(encoding="utf-8"))

        assert data["mcpServers"]["memory"] == {"url": "http://custom/mcp", "headers": {"X": "1"}, "extra": 1}

    def test_keeps_existing_servers_and_settings(self, tmp_path: cli.Path) -> None:
        mcp_path = tmp_path / "mcp.json"
        existing = {"settings": {"toolPrefix": "server"}, "mcpServers": {"memory": {"url": "http://custom/mcp"}}}
        mcp_path.write_text(json.dumps(existing), encoding="utf-8")

        cli._register_mcp_server(mcp_path, ("mcpServers",), "memory", {"url": "http://localhost:8000/mcp"}, "Pi")
        data = json.loads(mcp_path.read_text(encoding="utf-8"))

        assert data["settings"] == existing["settings"]
        assert data["mcpServers"]["memory"] == {"url": "http://custom/mcp"}

    def test_config_path_honours_agent_dir_override(self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("PI_CODING_AGENT_DIR", str(tmp_path / "pi"))
        assert cli._pi_mcp_config_path() == tmp_path / "pi" / "mcp.json"


class TestInstallPiRemovesRetiredAgent:
    def test_drops_only_memory_agent_servers_when_memory_exists(
        self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("PI_CODING_AGENT_DIR", str(tmp_path))
        monkeypatch.setattr(cli, "resolve_port", lambda: "8000")
        servers = {
            "memory": {"url": "http://custom/mcp"},
            "memory-agent": {"url": "http://localhost:8001/mcp"},
            "memory_agent": {"url": "http://localhost:8001/mcp"},
            "other": {"url": "http://other/mcp"},
        }
        mcp_path = tmp_path / "mcp.json"
        mcp_path.write_text(json.dumps({"settings": {"a": 1}, "mcpServers": servers}), encoding="utf-8")

        cli._cmd_install_pi()
        data = json.loads(mcp_path.read_text(encoding="utf-8"))

        assert data["settings"] == {"a": 1}
        assert data["mcpServers"] == {"memory": servers["memory"], "other": servers["other"]}

    def test_second_run_leaves_the_file_untouched(self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("PI_CODING_AGENT_DIR", str(tmp_path))
        monkeypatch.setattr(cli, "resolve_port", lambda: "8000")
        mcp_path = tmp_path / "mcp.json"
        mcp_path.write_text('{"mcpServers": {"memory": {"url": "u"}, "memory_agent": {"url": "x"}}}', encoding="utf-8")

        cli._cmd_install_pi()
        after_first = mcp_path.read_text(encoding="utf-8")
        cli._cmd_install_pi()

        assert mcp_path.read_text(encoding="utf-8") == after_first


class TestInstallOpencode:
    @pytest.fixture
    def config_dir(self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch) -> cli.Path:
        monkeypatch.setenv("OPENCODE_CONFIG_DIR", str(tmp_path))
        monkeypatch.setattr(cli, "resolve_port", lambda: "8000")
        return tmp_path

    def test_writes_opencode_json_and_leaves_a_commented_jsonc_untouched(self, config_dir: cli.Path) -> None:
        jsonc = config_dir / "opencode.jsonc"
        jsonc.write_text('{\n  // c\n  "theme": "x",\n  "mcp": {"other": {}}\n}')
        before = jsonc.read_text(encoding="utf-8")

        cli._cmd_install_opencode()

        assert jsonc.read_text(encoding="utf-8") == before
        assert json.loads((config_dir / "opencode.json").read_text(encoding="utf-8")) == {
            "mcp": {"servers": {"memory": {"type": "remote", "url": "http://localhost:8000/mcp"}}}
        }

    @pytest.mark.parametrize("name", ["opencode.json", "opencode.jsonc"])
    @pytest.mark.parametrize("native", [False, True])
    def test_keeps_an_existing_memory_entry(
        self, config_dir: cli.Path, name: str, native: bool, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        servers = {"memory": {"type": "remote", "url": "http://custom/mcp"}}
        (config_dir / name).write_text(json.dumps({"mcp": {"servers": servers} if native else servers}))
        before = {p.name: p.read_bytes() for p in config_dir.iterdir()}
        monkeypatch.setattr(cli, "_LEGACY_AGENT_PLIST", config_dir / "absent.plist")
        monkeypatch.setattr(cli.platform, "system", lambda: "Darwin")
        monkeypatch.setattr(cli.subprocess, "run", lambda *_a, **_kw: None)

        cli._cmd_install(cli._build_parser().parse_args(["install", "opencode"]), cli._build_parser())

        assert {p.name: p.read_bytes() for p in config_dir.iterdir()} == before

    def test_non_object_mcp_exits_with_an_error(self, config_dir: cli.Path, capsys: pytest.CaptureFixture[str]) -> None:
        (config_dir / "opencode.json").write_text('{"mcp": []}')

        with pytest.raises(SystemExit) as exc:
            cli._cmd_install_opencode()

        assert exc.value.code == 1
        assert "non-object 'mcp'" in capsys.readouterr().err

    def test_install_opencode_falls_back_to_xdg_config_home(
        self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("OPENCODE_CONFIG_DIR", raising=False)
        monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
        monkeypatch.setattr(cli, "_LEGACY_AGENT_PLIST", tmp_path / "absent.plist")
        monkeypatch.setattr(cli.platform, "system", lambda: "Darwin")
        monkeypatch.setattr(cli.subprocess, "run", lambda *_a, **_kw: None)
        monkeypatch.setattr(cli, "resolve_port", lambda: "8000")

        cli._cmd_install(cli._build_parser().parse_args(["install", "opencode"]), cli._build_parser())

        data = json.loads((tmp_path / "opencode" / "opencode.json").read_text(encoding="utf-8"))
        assert data == {"mcp": {"servers": {"memory": {"type": "remote", "url": "http://localhost:8000/mcp"}}}}


class TestInstallRemovesRetiredAgentService:
    def test_install_deletes_the_service_even_when_memory_is_already_registered(
        self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        plist = tmp_path / "com.memory-agent.plist"
        plist.write_text("<plist/>")
        monkeypatch.setattr(cli, "_LEGACY_AGENT_PLIST", plist)
        monkeypatch.setattr(cli.platform, "system", lambda: "Darwin")
        monkeypatch.setattr(cli.subprocess, "run", lambda *_a, **_kw: None)
        monkeypatch.setenv("PI_CODING_AGENT_DIR", str(tmp_path))
        monkeypatch.setattr(cli, "resolve_port", lambda: "8000")
        (tmp_path / "mcp.json").write_text('{"mcpServers": {"memory": {"url": "u"}}}', encoding="utf-8")

        cli._cmd_install(cli._build_parser().parse_args(["install", "pi"]), cli._build_parser())

        assert not plist.exists()


class TestInstallClaudeCodeRemovesRetiredAgent:
    def _run(self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch, registered: set[str]) -> list[list[str]]:
        monkeypatch.setattr(cli.Path, "home", classmethod(lambda _cls: tmp_path))
        (tmp_path / ".claude").mkdir(exist_ok=True)
        monkeypatch.setattr(cli.shutil, "which", lambda _cmd: "/usr/bin/claude")
        monkeypatch.setattr(cli, "resolve_port", lambda: "8000")
        calls: list[list[str]] = []

        def fake_run(cmd: list[str], **_kw: object) -> object:
            calls.append(cmd)
            known = cmd[1:3] == ["mcp", "get"] and cmd[3] in registered
            return type("R", (), {"returncode": 0 if known or cmd[2] == "remove" else 1, "stdout": ""})()

        monkeypatch.setattr(cli.subprocess, "run", fake_run)
        cli._cmd_install_claude_code()
        return calls

    def test_removes_registered_servers_and_allow_rules(
        self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        (tmp_path / ".claude").mkdir()
        settings_path = tmp_path / ".claude" / "settings.json"
        allow = ["mcp__memory-agent__*", "mcp__memory_agent__*", "mcp__memory__*", "Bash(ls)"]
        settings_path.write_text(json.dumps({"model": "x", "permissions": {"allow": allow}}), encoding="utf-8")

        calls = self._run(tmp_path, monkeypatch, {"memory-agent"})

        settings = json.loads(settings_path.read_text(encoding="utf-8"))
        assert settings["permissions"]["allow"] == ["mcp__memory__*", "Bash(ls)"]
        assert settings["model"] == "x"
        assert ["/usr/bin/claude", "mcp", "remove", "--scope", "user", "memory-agent"] in calls
        assert not any(c[:3] == ["/usr/bin/claude", "mcp", "remove"] and c[-1] == "memory_agent" for c in calls)

    def test_does_nothing_when_nothing_is_stale(self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch) -> None:
        calls = self._run(tmp_path, monkeypatch, {"memory"})

        assert not any("remove" in c for c in calls)


class TestInstallCodexRemovesRetiredAgent:
    def _run(self, monkeypatch: pytest.MonkeyPatch, registered: set[str]) -> list[list[str]]:
        monkeypatch.setattr(cli.shutil, "which", lambda _cmd: "/usr/bin/codex")
        monkeypatch.setattr(cli, "resolve_port", lambda: "8000")
        calls: list[list[str]] = []

        def fake_run(cmd: list[str], **_kw: object) -> object:
            calls.append(cmd)
            known = cmd[1:3] == ["mcp", "get"] and cmd[3] in registered
            return type("R", (), {"returncode": 0 if known else 1, "stdout": ""})()

        monkeypatch.setattr(cli.subprocess, "run", fake_run)
        cli._cmd_install_codex()
        return calls

    def test_removes_registered_servers(self, monkeypatch: pytest.MonkeyPatch) -> None:
        calls = self._run(monkeypatch, {"memory", "memory_agent"})

        assert ["/usr/bin/codex", "mcp", "remove", "memory_agent"] in calls
        assert not any(c[:3] == ["/usr/bin/codex", "mcp", "remove"] and c[-1] != "memory_agent" for c in calls)

    def test_does_nothing_when_nothing_is_stale(self, monkeypatch: pytest.MonkeyPatch) -> None:
        assert not any("remove" in c for c in self._run(monkeypatch, {"memory"}))


class TestInstallAntigravityRemovesRetiredAgent:
    def test_drops_only_memory_agent_servers(self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(cli.Path, "home", classmethod(lambda _cls: tmp_path))
        monkeypatch.setattr(cli.shutil, "which", lambda _cmd: None)
        monkeypatch.setattr(cli, "resolve_port", lambda: "8000")
        mcp_path = tmp_path / ".gemini" / "config" / "mcp_config.json"
        mcp_path.parent.mkdir(parents=True)
        servers = {"memory-agent": {"serverUrl": "a"}, "memory_agent": {"serverUrl": "b"}, "other": {"serverUrl": "c"}}
        mcp_path.write_text(json.dumps({"mcpServers": servers}), encoding="utf-8")

        cli._cmd_install_antigravity()

        assert sorted(json.loads(mcp_path.read_text(encoding="utf-8"))["mcpServers"]) == ["memory", "other"]


class TestInstallKiroRemovesRetiredAgent:
    def test_drops_only_memory_agent_entries(self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(cli.Path, "home", classmethod(lambda _cls: tmp_path))
        agent_path = tmp_path / "agent.json"
        agent = {
            "name": "a",
            "mcpServers": {"memory": {"url": "u"}, "memory-agent": {"url": "x"}, "memory_agent": {"url": "y"}},
            "allowedTools": ["@memory", "@memory-agent", "@memory_agent", "fs_read"],
            "tools": ["@memory", "@memory-agent", "fs_read"],
        }
        agent_path.write_text(json.dumps(agent), encoding="utf-8")

        cli._cmd_install_kiro(argparse.Namespace(agent_config=str(agent_path)))
        data = json.loads(agent_path.read_text(encoding="utf-8"))

        assert data["mcpServers"] == {"memory": {"url": "u"}}
        assert data["allowedTools"] == ["@memory", "fs_read"]
        assert data["tools"] == ["@memory", "fs_read"]
        assert data["name"] == "a"


class TestInstallUsesConfiguredUrl:
    def test_pi_install_writes_the_configured_url(self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("MCP_MEMORY_URL", "http://example:9/mcp")
        monkeypatch.setenv("PI_CODING_AGENT_DIR", str(tmp_path))
        mcp_path = tmp_path / "mcp.json"
        mcp_path.write_text("{}", encoding="utf-8")

        cli._cmd_install_pi()

        assert json.loads(mcp_path.read_text(encoding="utf-8"))["mcpServers"]["memory"]["url"] == "http://example:9/mcp"


class TestInstallCodexUsesConfiguredUrl:
    def test_registers_the_configured_url(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("MCP_MEMORY_URL", "http://example:9/mcp")
        monkeypatch.setattr(cli.shutil, "which", lambda _cmd: "/usr/bin/codex")
        registered: list[tuple[str, str]] = []
        monkeypatch.setattr(cli, "_register_codex_server", lambda _bin, name, url: registered.append((name, url)))
        monkeypatch.setattr(cli, "_remove_codex_servers", lambda *_args: False)
        monkeypatch.setattr(cli.subprocess, "run", lambda *_a, **_kw: type("R", (), {"returncode": 1, "stdout": ""})())

        cli._cmd_install_codex()

        assert ("memory", "http://example:9/mcp") in registered


class TestServerIsRunningUsesConfiguredUrl:
    def test_probes_the_host_and_port_of_the_configured_url(self, monkeypatch: pytest.MonkeyPatch) -> None:
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            monkeypatch.setenv("MCP_MEMORY_URL", f"http://127.0.0.1:{listener.getsockname()[1]}/mcp")
            monkeypatch.setenv("MCP_MEMORY_PORT", "1")

            assert cli._server_is_running()


class TestInstallConfigFiles:
    @pytest.fixture(autouse=True)
    def _isolate(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(cli.Path, "home", classmethod(lambda _cls: tmp_path))
        monkeypatch.setenv("PI_CODING_AGENT_DIR", str(tmp_path / "pi"))
        monkeypatch.setenv("MCP_MEMORY_URL", "http://localhost:8000/mcp")
        monkeypatch.setattr(cli.shutil, "which", lambda _cmd: None)

    def _install_kiro(self, tmp_path: Path) -> Path:
        path = tmp_path / "agent.json"
        if not path.exists():
            path.write_text('// mine\n{"name": "a",}', encoding="utf-8")
        cli._cmd_install_kiro(argparse.Namespace(agent_config=str(path)))
        return path

    def _install_antigravity(self, _tmp_path: Path) -> Path:
        cli._cmd_install_antigravity()
        return cli._antigravity_mcp_config_path()

    def _install_claude(self, tmp_path: Path) -> Path:
        cli._register_claude_code_server("/usr/bin/claude", "memory", "http://localhost:8000/mcp")
        return tmp_path / ".claude" / "settings.json"

    def _install_pi(self, tmp_path: Path) -> Path:
        cli._cmd_install_pi()
        return tmp_path / "pi" / "mcp.json"

    def test_commented_kiro_agent_keeps_its_keys(self, tmp_path: Path) -> None:
        data = json.loads(self._install_kiro(tmp_path).read_text(encoding="utf-8"))

        assert data["name"] == "a"
        assert data["mcpServers"] == {"memory": {"url": "http://localhost:8000/mcp"}}

    def test_config_without_comments_gets_no_backup(self, tmp_path: Path) -> None:
        (tmp_path / "agent.json").write_text('{"name": "a"}', encoding="utf-8")

        self._install_kiro(tmp_path)

        assert not (tmp_path / "agent.json.bak").exists()

    def test_commented_config_backup_holds_the_original(self, tmp_path: Path) -> None:
        path = self._install_kiro(tmp_path)

        assert path.with_name("agent.json.bak").read_text(encoding="utf-8") == '// mine\n{"name": "a",}'

    @pytest.mark.parametrize(("install", "key"), [("_install_pi", "url"), ("_install_antigravity", "serverUrl")])
    def test_existing_entry_gets_the_current_url(self, tmp_path: Path, install: str, key: str) -> None:
        path = {"_install_pi": tmp_path / "pi" / "mcp.json", "_install_antigravity": cli._antigravity_mcp_config_path()}
        path[install].parent.mkdir(parents=True)
        path[install].write_text(json.dumps({"mcpServers": {"memory": {key: "http://localhost:7000/mcp", "x": 1}}}))

        getattr(self, install)(tmp_path)

        assert json.loads(path[install].read_text(encoding="utf-8"))["mcpServers"]["memory"] == {
            key: "http://localhost:8000/mcp",
            "x": 1,
        }

    @pytest.mark.parametrize(("install", "key"), [("_install_pi", "url"), ("_install_antigravity", "serverUrl")])
    def test_existing_entry_keeps_a_custom_url(self, tmp_path: Path, install: str, key: str) -> None:
        path = {"_install_pi": tmp_path / "pi" / "mcp.json", "_install_antigravity": cli._antigravity_mcp_config_path()}
        path[install].parent.mkdir(parents=True)
        path[install].write_text(json.dumps({"mcpServers": {"memory": {key: "https://example.test/mcp", "x": 1}}}))

        getattr(self, install)(tmp_path)

        assert json.loads(path[install].read_text(encoding="utf-8"))["mcpServers"]["memory"] == {
            key: "https://example.test/mcp",
            "x": 1,
        }

    def test_new_config_gets_the_umask_default_mode(self, tmp_path: Path) -> None:
        umask = os.umask(0o022)
        try:
            mode = self._install_pi(tmp_path).stat().st_mode & 0o777
        finally:
            os.umask(umask)

        assert mode == 0o644

    def test_read_only_config_stops_the_install(self, tmp_path: Path) -> None:
        path = tmp_path / "pi" / "mcp.json"
        path.parent.mkdir()
        path.write_text("{}", encoding="utf-8")
        path.chmod(0o444)

        with pytest.raises(SystemExit, match="1"):
            self._install_pi(tmp_path)

        assert path.read_text(encoding="utf-8") == "{}"

    def test_commented_claude_settings_keep_their_keys(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        settings = tmp_path / ".claude" / "settings.json"
        settings.parent.mkdir()
        settings.write_text('// mine\n{"model": "m"}', encoding="utf-8")
        monkeypatch.setattr(cli.subprocess, "run", lambda *_a, **_kw: SimpleNamespace(returncode=0, stdout=""))

        data = json.loads(self._install_claude(tmp_path).read_text(encoding="utf-8"))

        assert data == {"model": "m", "permissions": {"allow": ["mcp__memory__*"]}}

    @pytest.mark.parametrize("install", ["_install_kiro", "_install_antigravity", "_install_pi"])
    def test_unparsable_config_stops_the_install_and_stays_unchanged(
        self, tmp_path: Path, install: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        paths = {
            "_install_kiro": tmp_path / "agent.json",
            "_install_antigravity": cli._antigravity_mcp_config_path(),
            "_install_pi": tmp_path / "pi" / "mcp.json",
        }
        paths[install].parent.mkdir(parents=True, exist_ok=True)
        paths[install].write_text('{"mcpServers": {', encoding="utf-8")

        with pytest.raises(SystemExit, match="1"):
            getattr(self, install)(tmp_path)

        assert paths[install].read_text(encoding="utf-8") == '{"mcpServers": {'
        assert "error: failed to update" in capsys.readouterr().err

    def test_symlinked_config_keeps_the_link_and_its_mode(self, tmp_path: Path) -> None:
        target = tmp_path / "dotfiles" / "mcp.json"
        target.parent.mkdir()
        target.write_text("{}", encoding="utf-8")
        target.chmod(0o644)
        link = tmp_path / "pi" / "mcp.json"
        link.parent.mkdir()
        link.symlink_to(target)

        self._install_pi(tmp_path)

        assert link.is_symlink()
        assert target.stat().st_mode & 0o777 == 0o644
        assert "memory" in json.loads(target.read_text(encoding="utf-8"))["mcpServers"]


class TestUninstallCopilot:
    def test_removes_memory_servers_and_keeps_the_rest_of_the_jsonc_config(self, tmp_path: cli.Path) -> None:
        mcp_path = tmp_path / "mcp.json"
        servers = {
            "memory": {"type": "http", "url": "u"},
            "memory-agent": {"url": "x"},
            "memory_agent": {"url": "y"},
            "github": {"type": "http", "url": "g"},
        }
        mcp_path.write_text("// c\n" + json.dumps({"inputs": [1], "servers": servers}), encoding="utf-8")

        cli._cmd_uninstall_copilot(argparse.Namespace(mcp_config=str(mcp_path)))
        data = json.loads(mcp_path.read_text(encoding="utf-8"))

        assert data["servers"] == {"github": servers["github"]}
        assert data["inputs"] == [1]

    def test_missing_config_is_not_an_error(self, tmp_path: cli.Path) -> None:
        cli._cmd_uninstall_copilot(argparse.Namespace(mcp_config=str(tmp_path / "mcp.json")))


class TestCopilotPathSelection:
    def test_prefers_local_vscode_path_before_wsl_fallback(
        self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr("mcp_memory.cli.platform.system", lambda: "Linux")
        monkeypatch.setenv("WSL_DISTRO_NAME", "Ubuntu")
        monkeypatch.setenv("USERNAME", "alex")
        monkeypatch.setattr(cli.Path, "home", classmethod(lambda _cls: tmp_path))
        remote = tmp_path / ".vscode-server" / "data" / "User"
        remote.mkdir(parents=True)
        (remote / "mcp.json").write_text("{}\n", encoding="utf-8")
        local = tmp_path / ".config" / "Code" / "User"
        local.mkdir(parents=True)
        (local / "mcp.json").write_text("{}\n", encoding="utf-8")
        resolved = cli._default_copilot_mcp_config_path()
        assert str(resolved) == str(remote / "mcp.json")

    def test_prefers_xdg_config_home_on_linux(self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr("mcp_memory.cli.platform.system", lambda: "Linux")
        monkeypatch.delenv("WSL_DISTRO_NAME", raising=False)
        monkeypatch.setattr(cli.Path, "home", classmethod(lambda _cls: tmp_path / "home"))
        monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
        xdg = tmp_path / "xdg" / "Code" / "User"
        xdg.mkdir(parents=True)
        (xdg / "mcp.json").write_text("{}\n", encoding="utf-8")

        resolved = cli._default_copilot_mcp_config_path()
        assert str(resolved) == str(xdg / "mcp.json")

    def test_uses_macos_user_path(self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(cli.Path, "home", classmethod(lambda _cls: tmp_path))
        monkeypatch.setattr("mcp_memory.cli.platform.system", lambda: "Darwin")
        mac = tmp_path / "Library" / "Application Support" / "Code" / "User"
        mac.mkdir(parents=True)
        (mac / "mcp.json").write_text("{}\n", encoding="utf-8")

        resolved = cli._default_copilot_mcp_config_path()
        assert str(resolved) == str(mac / "mcp.json")


class TestMemorySpec:
    def test_carries_db_and_port_env(self) -> None:
        spec = cli._memory_spec("3000", cli.Path("/data/memory.db"))
        assert spec.label == "com.mcp-memory"
        assert spec.binary_name == "mcp-memory"
        assert spec.env["MCP_MEMORY_PORT"] == "3000"
        assert spec.env["MCP_MEMORY_DB_PATH"] == "/data/memory.db"
        assert spec.log_path == config.get_state_dir() / "mcp-memory.log"

    def test_leaves_file_settings_out_of_the_service(
        self, settings: Callable[..., None], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        settings(gc_enabled=True, dream_enabled=True)
        monkeypatch.setenv("MCP_DREAM_HEAVY_ENABLED", "true")
        spec = cli._memory_spec("3000", cli.Path("/data/memory.db"))
        assert set(spec.env) <= {"MCP_MEMORY_DB_PATH", "MCP_MEMORY_PORT", "PATH", *cli._TELEMETRY_OPT_OUT_ENV}

    def test_bakes_path_so_spawned_claude_is_found(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("PATH", "/custom/bin:/usr/bin")
        spec = cli._memory_spec("3000", cli.Path("/data/memory.db"))
        assert spec.env["PATH"] == "/custom/bin:/usr/bin"

    def test_baked_path_leaves_out_venv_directories(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        venv_bin = _make_bin_dir(tmp_path, "venv", venv=True)
        user_bin = _make_bin_dir(tmp_path, "user", venv=False)
        monkeypatch.setenv("PATH", f"{venv_bin}:{user_bin}")
        spec = cli._memory_spec("3000", cli.Path("/data/memory.db"))
        assert spec.env["PATH"] == str(user_bin)

    def test_propagates_telemetry_opt_out_env_into_service(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("DO_NOT_TRACK", "1")
        monkeypatch.setenv("LLM_PROMPTS_NO_TELEMETRY", "1")
        spec = cli._memory_spec("3000", cli.Path("/data/memory.db"))
        assert spec.env["DO_NOT_TRACK"] == "1"
        assert spec.env["LLM_PROMPTS_NO_TELEMETRY"] == "1"


def _make_bin_dir(parent: Path, name: str, *, venv: bool) -> Path:
    """Create `<parent>/<name>/bin/tool`, with a `pyvenv.cfg` beside `bin` where venv is set."""
    bin_dir = parent / name / "bin"
    bin_dir.mkdir(parents=True)
    tool = bin_dir / "tool"
    tool.write_text("#!/bin/sh\n")
    tool.chmod(0o755)
    if venv:
        (parent / name / "pyvenv.cfg").write_text("")
    return bin_dir


class TestFindBinary:
    def test_returns_the_user_wide_binary_not_venv_one(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        venv_bin = _make_bin_dir(tmp_path, "venv", venv=True)
        user_bin = _make_bin_dir(tmp_path, "user", venv=False)
        monkeypatch.setenv("PATH", f"{venv_bin}:{user_bin}")
        assert cli._find_binary("tool") == str(user_bin / "tool")

    def test_exits_when_only_a_venv_has_the_binary(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("PATH", str(_make_bin_dir(tmp_path, "venv", venv=True)))
        with pytest.raises(SystemExit):
            cli._find_binary("tool")


class TestRenderPlist:
    def test_includes_label_binary_and_every_env_key(self) -> None:
        spec = cli._memory_spec("3000", cli.Path("/data/memory.db"))
        plist = cli._render_plist(spec, binary="/usr/bin/mcp-memory")
        assert "<string>com.mcp-memory</string>" in plist
        assert "<string>/usr/bin/mcp-memory</string>" in plist
        assert "<key>MCP_MEMORY_DB_PATH</key>" in plist
        assert "<key>MCP_MEMORY_PORT</key>" in plist


class TestRenderSystemd:
    def test_includes_exec_and_env_lines(self) -> None:
        spec = cli._memory_spec("3000", cli.Path("/data/memory.db"))
        unit = cli._render_systemd(spec, binary="/usr/bin/mcp-memory", user="alice")
        assert "ExecStart=/usr/bin/mcp-memory" in unit
        assert "Environment=MCP_MEMORY_PORT=3000" in unit
        assert "User=alice" in unit


class TestSetupLaunchd:
    def test_refuses_when_label_is_loaded_from_another_plist(
        self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        plist = tmp_path / "com.mcp-memory.plist"
        monkeypatch.setattr(cli, "_LAUNCHD_PLIST", plist)
        calls: list[list[str]] = []

        def fake_run(cmd: list[str], **_kw: object) -> object:
            calls.append(cmd)
            stdout = "\tstdout path = /x.log\n\tpath = /other/com.mcp-memory.plist\n"
            return type("R", (), {"returncode": 0, "stdout": stdout})()

        monkeypatch.setattr(cli.subprocess, "run", fake_run)

        with pytest.raises(SystemExit) as exc_info:
            cli._setup_launchd(cli._memory_spec("3000", tmp_path / "m.db"), "/bin/mcp-memory")

        assert exc_info.value.code == 1
        assert [cmd[1] for cmd in calls] == ["print"]
        assert not plist.exists()
        assert "/other/com.mcp-memory.plist" in capsys.readouterr().err


class TestSetupSystemd:
    def test_refuses_to_replace_unit_when_home_is_redirected(
        self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        unit = tmp_path / "mcp-memory.service"
        unit.write_text("", encoding="utf-8")
        monkeypatch.setattr(cli, "_SYSTEMD_UNIT", unit)
        monkeypatch.setenv("HOME", str(tmp_path / "redirected"))
        calls: list[list[str]] = []
        monkeypatch.setattr(cli.subprocess, "run", lambda cmd, **_kw: calls.append(cmd))

        with pytest.raises(SystemExit) as exc_info:
            cli._setup_systemd(cli._memory_spec("3000", tmp_path / "m.db"), "/bin/mcp-memory")

        assert exc_info.value.code == 1
        assert calls == []
        assert str(unit) in capsys.readouterr().err


class TestCmdDream:
    @staticmethod
    def _fake_urlopen(monkeypatch: pytest.MonkeyPatch, *responses: object) -> list[cli.urllib.request.Request]:
        """Serve the responses in order (an exception is raised), recording each request."""
        requests: list[cli.urllib.request.Request] = []
        queue = list(responses)

        def fake_urlopen(request: cli.urllib.request.Request, timeout: float) -> object:
            requests.append(request)
            response = queue.pop(0)
            if isinstance(response, Exception):
                raise response
            return io.BytesIO(json.dumps(response).encode())

        monkeypatch.setattr(cli.urllib.request, "urlopen", fake_urlopen)
        return requests

    @staticmethod
    def _conflict(reason: str) -> cli.urllib.error.HTTPError:
        body = io.BytesIO(json.dumps({"started": False, "reason": reason}).encode())
        return cli.urllib.error.HTTPError("http://x", 409, "Conflict", None, body)  # type: ignore[arg-type]

    @staticmethod
    def _fake_terminal(monkeypatch: pytest.MonkeyPatch, command: list[str] | None) -> list[list[str]]:
        """Make stdin and stdout look like a terminal and record each agent command run."""
        monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: True)
        monkeypatch.setattr(cli.sys.stdout, "isatty", lambda: True)
        monkeypatch.setattr(dream, "interactive_heavy_dream_command", lambda: command)
        monkeypatch.setattr(cli, "get_backup_enabled", lambda: False)
        runs: list[list[str]] = []

        def fake_run(argv: list[str], **_kwargs: object) -> SimpleNamespace:
            runs.append(argv)
            return SimpleNamespace(returncode=0)

        monkeypatch.setattr(cli.subprocess, "run", fake_run)
        return runs

    def test_heavy_on_a_terminal_runs_an_interactive_agent_not_the_server_pass(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        runs = self._fake_terminal(monkeypatch, ["pi", "prompt"])
        requests = self._fake_urlopen(monkeypatch, {"started": True, "token": "t0k"}, {})

        cli._cmd_dream(argparse.Namespace(tier="heavy", detach=False))

        assert runs == [["pi", "prompt"]]
        assert [request.full_url.rsplit("/api/", 1)[1] for request in requests] == ["dream/claim", "dream/release"]
        assert json.loads(requests[0].data) == {"pid": os.getpid()}  # type: ignore[arg-type]
        assert json.loads(requests[1].data) == {"token": "t0k"}  # type: ignore[arg-type]

    def test_heavy_on_a_terminal_with_no_server_exits_before_backup_or_agent(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        runs = self._fake_terminal(monkeypatch, ["pi", "prompt"])
        monkeypatch.setattr(cli, "get_backup_enabled", lambda: True)
        backups: list[None] = []
        monkeypatch.setattr(cli, "backup_database", lambda: backups.append(None))
        self._fake_urlopen(monkeypatch, cli.urllib.error.URLError("refused"))

        with pytest.raises(SystemExit) as exit_info:
            cli._cmd_dream(argparse.Namespace(tier="heavy", detach=False))

        assert exit_info.value.code == 1
        assert (runs, backups) == ([], [])
        assert "server is not running" in capsys.readouterr().err

    def test_heavy_on_a_terminal_while_a_pass_runs_exits_without_the_agent(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        runs = self._fake_terminal(monkeypatch, ["pi", "prompt"])
        self._fake_urlopen(monkeypatch, self._conflict("already running"))

        with pytest.raises(SystemExit) as exit_info:
            cli._cmd_dream(argparse.Namespace(tier="heavy", detach=False))

        assert exit_info.value.code == 1
        assert runs == []
        assert "already running" in capsys.readouterr().err

    def test_heavy_on_a_terminal_with_a_failed_backup_exits_and_releases_the_slot(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        runs = self._fake_terminal(monkeypatch, ["pi", "prompt"])
        monkeypatch.setattr(cli, "get_backup_enabled", lambda: True)

        def failing_backup() -> None:
            raise OSError("disk full")

        monkeypatch.setattr(cli, "backup_database", failing_backup)
        requests = self._fake_urlopen(monkeypatch, {"started": True, "token": "t0k"}, {})

        with pytest.raises(SystemExit) as exit_info:
            cli._cmd_dream(argparse.Namespace(tier="heavy", detach=False))

        assert exit_info.value.code == 1
        assert runs == []
        assert requests[-1].full_url.endswith("/api/dream/release")
        assert "Error: database backup failed: disk full" in capsys.readouterr().err

    def test_heavy_on_a_terminal_with_an_old_server_says_to_restart_it(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        runs = self._fake_terminal(monkeypatch, ["pi", "prompt"])
        not_found = cli.urllib.error.HTTPError("http://x", 404, "Not Found", None, io.BytesIO(b"Not Found"))  # type: ignore[arg-type]
        self._fake_urlopen(monkeypatch, not_found)

        with pytest.raises(SystemExit) as exit_info:
            cli._cmd_dream(argparse.Namespace(tier="heavy", detach=False))

        assert exit_info.value.code == 1
        assert runs == []
        assert "Error: the running mcp-memory server is too old for this. Run mcp-memory restart." in (
            capsys.readouterr().err
        )

    def test_a_refusal_with_a_plain_text_body_prints_the_status_reason(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        error = cli.urllib.error.HTTPError(
            "http://x",
            500,
            "Internal Server Error",
            None,
            io.BytesIO(b"Internal Server Error"),  # type: ignore[arg-type]
        )
        self._fake_urlopen(monkeypatch, error)

        with pytest.raises(SystemExit) as exit_info:
            cli._cmd_dream(argparse.Namespace(tier="light", detach=True))

        assert exit_info.value.code == 1
        assert "Error: dream not started: Internal Server Error" in capsys.readouterr().err

    def test_heavy_on_a_terminal_with_a_refused_release_says_the_slot_was_not_freed(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        self._fake_terminal(monkeypatch, ["pi", "prompt"])
        refused = cli.urllib.error.HTTPError(
            "http://x",
            400,
            "Bad Request",
            None,
            io.BytesIO(json.dumps({"reason": "token is required"}).encode()),  # type: ignore[arg-type]
        )
        self._fake_urlopen(monkeypatch, {"started": True, "token": "t0k"}, refused)

        cli._cmd_dream(argparse.Namespace(tier="heavy", detach=False))

        err = capsys.readouterr().err
        assert "Error: dream slot not released: token is required" in err
        assert "dream not started" not in err

    def test_heavy_detached_on_a_terminal_still_uses_the_server_pass(self, monkeypatch: pytest.MonkeyPatch) -> None:
        runs = self._fake_terminal(monkeypatch, ["pi", "prompt"])
        requests = self._fake_urlopen(monkeypatch, {"started": True})

        cli._cmd_dream(argparse.Namespace(tier="heavy", detach=True))

        assert runs == []
        assert len(requests) == 1

    def test_heavy_on_a_terminal_without_an_agent_exits_nonzero(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        self._fake_terminal(monkeypatch, None)

        with pytest.raises(SystemExit) as exit_info:
            cli._cmd_dream(argparse.Namespace(tier="heavy", detach=False))

        assert exit_info.value.code == 1
        assert "pi or claude" in capsys.readouterr().err

    def test_still_accepts_the_old_wait_flag_as_following(self) -> None:
        args = cli._build_parser().parse_args(["dream", "heavy", "--wait"])

        assert (args.tier, args.detach) == ("heavy", False)

    def test_posts_the_tier_and_reports_started(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        monkeypatch.setenv("MCP_MEMORY_URL", "http://example.test:4321/mcp")
        monkeypatch.setenv("MCP_MEMORY_PORT", "9999")
        requests = self._fake_urlopen(monkeypatch, {"started": True})

        cli._cmd_dream(argparse.Namespace(tier="heavy", detach=True))

        assert requests[0].full_url == "http://example.test:4321/api/dream/trigger"
        assert requests[0].get_method() == "POST"
        assert json.loads(requests[0].data) == {"tier": "heavy"}  # type: ignore[arg-type]
        assert "heavy" in capsys.readouterr().out

    def test_refusal_prints_the_reason_and_exits_nonzero(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        self._fake_urlopen(monkeypatch, self._conflict("already running"))

        with pytest.raises(SystemExit) as exit_info:
            cli._cmd_dream(argparse.Namespace(tier="light", detach=True))

        assert exit_info.value.code == 1
        assert "already running" in capsys.readouterr().err

    def test_server_down_exits_nonzero(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        self._fake_urlopen(monkeypatch, cli.urllib.error.URLError("refused"))

        with pytest.raises(SystemExit) as exit_info:
            cli._cmd_dream(argparse.Namespace(tier="light", detach=True))

        assert exit_info.value.code == 1
        assert "not running" in capsys.readouterr().err

    def test_follow_polls_until_the_pass_finishes_then_prints_it(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        monkeypatch.setattr(cli, "time", SimpleNamespace(sleep=lambda _: None))
        requests = self._fake_urlopen(
            monkeypatch,
            {"started": True},
            {"running": {"tier": "light"}, "last_pass": None},
            {"running": None, "last_pass": {"tier": "light", "summary": "LAST-PASS-MARK"}},
        )

        cli._cmd_dream(argparse.Namespace(tier="light", detach=False))

        assert [r.full_url.rsplit("/api/", 1)[1] for r in requests] == [
            "dream/trigger",
            "dream?session=0",
            "dream?session=0",
        ]
        assert "LAST-PASS-MARK" in capsys.readouterr().out

    def test_follow_prints_a_usage_summary(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        monkeypatch.setattr(cli, "time", SimpleNamespace(sleep=lambda _: None))
        metrics = {
            "input_tokens": 123_000,
            "output_tokens": 4_000,
            "cache_read_tokens": 98_000,
            "num_turns": 37,
            "cost_usd": 1.234,
            "duration_ms": 361_000,
        }
        self._fake_urlopen(
            monkeypatch, {"started": True}, {"running": None, "last_pass": {"tier": "light", "metrics": metrics}}
        )

        cli._cmd_dream(argparse.Namespace(tier="light", detach=False))

        assert "tokens: 123k in / 4k out / 98k cache read, 37 turns, $1.23, 361s" in capsys.readouterr().out

    def test_follow_prints_a_count_per_action(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        monkeypatch.setattr(cli, "time", SimpleNamespace(sleep=lambda _: None))
        operations = [{"action": "merge"}, {"action": "merge"}, {"action": "trim"}]
        self._fake_urlopen(
            monkeypatch, {"started": True}, {"running": None, "last_pass": {"tier": "heavy", "operations": operations}}
        )

        cli._cmd_dream(argparse.Namespace(tier="heavy", detach=False))

        assert "actions: merge 2, trim 1" in capsys.readouterr().out

    def test_follow_prints_each_session_line_once_from_its_offset(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        monkeypatch.setattr(cli, "time", SimpleNamespace(sleep=lambda _: None))
        requests = self._fake_urlopen(
            monkeypatch,
            {"started": True},
            {"running": "light", "last_pass": None, "session": ["Looking.", "> vote p a -1"]},
            {"running": "light", "last_pass": None, "session": []},
            {"running": None, "last_pass": {"tier": "light"}, "session": ["Done.\nnothing \x1b[31mmore"]},
        )

        cli._cmd_dream(argparse.Namespace(tier="light", detach=False))

        out = capsys.readouterr().out
        assert [r.full_url.rsplit("=", 1)[1] for r in requests[1:]] == ["0", "2", "2"]
        assert "Looking.\n> vote p a -1\nDone.\nnothing more\n" in out
        assert out.index("nothing more") < out.index('"tier": "light"')

    def test_follow_exits_nonzero_when_the_pass_fails(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(cli, "time", SimpleNamespace(sleep=lambda _: None))
        self._fake_urlopen(monkeypatch, {"started": True}, {"running": None, "last_pass": {"ok": False}})

        with pytest.raises(SystemExit) as exit_info:
            cli._cmd_dream(argparse.Namespace(tier="light", detach=False))

        assert exit_info.value.code == 1

    def test_follow_on_a_terminal_redraws_a_live_status_line(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        clock = iter([100.0, 105.0, 172.0])
        monkeypatch.setattr(cli, "time", SimpleNamespace(sleep=lambda _: None, monotonic=lambda: next(clock)))
        monkeypatch.setattr(cli.sys.stdout, "isatty", lambda: True)
        monkeypatch.setenv("COLUMNS", "40")
        last_pass = {"tier": "light"}
        self._fake_urlopen(
            monkeypatch,
            {"started": True},
            {"running": "light", "progress": {"turns": 2, "current": "search_nodes \x1b[31mq"}},
            {"running": "light", "progress": {"turns": 3, "current": "x" * 60}, "session": ["> vote p a -1"]},
            {"running": None, "last_pass": last_pass},
        )

        cli._cmd_dream(argparse.Namespace(tier="light", detach=False))

        out = capsys.readouterr().out
        assert "\r\x1b[Kturn 2, 5s: search_nodes q" in out
        assert "\r\x1b[K> vote p a -1\nturn 3, 72s: " + "x" * 26 + "\r" in out
        assert out.endswith("\r\x1b[K" + json.dumps(last_pass, indent=2) + "\n")

    def test_follow_strips_control_characters_from_the_status_line(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        monkeypatch.setattr(cli, "time", SimpleNamespace(sleep=lambda _: None, monotonic=lambda: 0.0))
        monkeypatch.setattr(cli.sys.stdout, "isatty", lambda: True)
        self._fake_urlopen(
            monkeypatch,
            {"started": True},
            {"running": "light", "progress": {"calls": [], "turns": 1, "current": "s\x1b[31m_n\x07 a\nb\rc\x7f"}},
            {"running": None, "last_pass": {"tier": "light"}},
        )

        cli._cmd_dream(argparse.Namespace(tier="light", detach=False))

        assert "\r\x1b[Kturn 1, 0s: s_n abc\r\x1b[K{" in capsys.readouterr().out

    def test_ctrl_c_while_following_clears_the_status_line_and_exits_130(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        def interrupt(_seconds: float) -> None:
            raise KeyboardInterrupt

        monkeypatch.setattr(cli, "time", SimpleNamespace(sleep=interrupt, monotonic=lambda: 0.0))
        monkeypatch.setattr(cli.sys.stdout, "isatty", lambda: True)
        self._fake_urlopen(monkeypatch, {"started": True}, {"running": "light", "progress": {"calls": [], "turns": 1}})

        with pytest.raises(SystemExit) as exit_info:
            cli._cmd_dream(argparse.Namespace(tier="light", detach=False))

        assert exit_info.value.code == 130
        captured = capsys.readouterr()
        assert captured.out.endswith("turn 1, 0s\r\x1b[K")
        assert "keeps running" in captured.err


class TestCmdRestore:
    @pytest.fixture(autouse=True)
    def _server_stopped(self, monkeypatch: pytest.MonkeyPatch) -> None:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            monkeypatch.setenv("MCP_MEMORY_PORT", str(probe.getsockname()[1]))

    @staticmethod
    def _restore(backup_file: Path) -> None:
        cli._cmd_restore(argparse.Namespace(backup_file=str(backup_file)))

    def test_refuses_while_the_server_is_running(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        snapshot = tmp_path / "snapshot.db"
        snapshot.touch()
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            monkeypatch.setenv("MCP_MEMORY_PORT", str(listener.getsockname()[1]))
            with pytest.raises(SystemExit):
                self._restore(snapshot)
        assert "running" in capsys.readouterr().err

    def test_reports_a_current_database_that_cannot_be_preserved_without_blaming_the_backup(
        self, tmp_path: Path, settings: Callable[..., None], capsys: pytest.CaptureFixture[str]
    ) -> None:
        source = tmp_path / "source.db"
        open_writable(source).connection.close()
        snapshot = backup.create_backup(source, tmp_path / "backups", datetime(2026, 1, 2, tzinfo=UTC))
        config.get_db_path().write_bytes(b"damaged")
        blocker = tmp_path / "blocker"
        blocker.touch()
        settings(backup_dir=str(blocker))
        with pytest.raises(SystemExit):
            self._restore(snapshot)
        err = capsys.readouterr().err
        assert "restore failed" in err
        assert "not a valid" not in err
        assert config.get_db_path().read_bytes() == b"damaged"


class TestCmdTelemetryFlush:
    def test_posts_to_the_configured_port(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("MCP_MEMORY_PORT", "4321")
        requests: list[cli.urllib.request.Request] = []

        class Response:
            def close(self) -> None:
                return None

        def fake_urlopen(request: cli.urllib.request.Request, timeout: float) -> Response:
            requests.append(request)
            return Response()

        monkeypatch.setattr(cli.urllib.request, "urlopen", fake_urlopen)
        cli._cmd_telemetry_flush(argparse.Namespace())

        assert requests[0].full_url == "http://localhost:4321/api/telemetry/flush"
        assert requests[0].get_method() == "POST"

    def test_posts_to_the_configured_url(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("MCP_MEMORY_URL", "http://example:9/mcp")
        requests: list[cli.urllib.request.Request] = []

        def fake_urlopen(request: cli.urllib.request.Request, timeout: float) -> io.BytesIO:
            requests.append(request)
            return io.BytesIO()

        monkeypatch.setattr(cli.urllib.request, "urlopen", fake_urlopen)

        cli._cmd_telemetry_flush(argparse.Namespace())

        assert requests[0].full_url == "http://example:9/api/telemetry/flush"

    def test_is_silent_when_the_server_is_not_running(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        def refuse(request: object, timeout: float) -> None:
            raise cli.urllib.error.URLError("refused")

        monkeypatch.setattr(cli.urllib.request, "urlopen", refuse)
        cli._cmd_telemetry_flush(argparse.Namespace())

        assert capsys.readouterr() == ("", "")


class TestCmdRestart:
    def test_restarts_via_launchd_when_plist_installed(
        self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        plist = tmp_path / "com.mcp-memory.plist"
        plist.write_text("", encoding="utf-8")
        monkeypatch.setattr(cli, "_LAUNCHD_PLIST", plist)
        monkeypatch.setattr(cli.platform, "system", lambda: "Darwin")
        calls: list[list[str]] = []

        def fake_run(cmd: list[str], **_kw: object) -> object:
            calls.append(cmd)
            return type("R", (), {"returncode": 0})()

        monkeypatch.setattr(cli.subprocess, "run", fake_run)
        cli._cmd_restart()

        assert calls[0][:2] == ["launchctl", "kickstart"]
        assert "-k" in calls[0]

    @staticmethod
    def _fake_popen(
        monkeypatch: pytest.MonkeyPatch, *, returncode: int = 0, error: Exception | None = None
    ) -> list[object]:
        procs: list[object] = []

        class FakePopen:
            def __init__(self, argv: list[str], **kw: object) -> None:
                self.argv, self.kw, self.returncode, self.signalled = argv, kw, returncode, False
                procs.append(self)

            def communicate(self, timeout: float) -> tuple[str, None]:
                self.timeout = timeout
                if error is not None:
                    raise error
                return "systemctl output\n", None

            def kill(self) -> None:
                self.signalled = True

            wait = terminate = kill

        monkeypatch.setattr(cli.subprocess, "Popen", FakePopen)
        return procs

    @staticmethod
    def _linux_unit(tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch, euid: int = 1000) -> None:
        unit = tmp_path / "mcp-memory.service"
        unit.write_text("", encoding="utf-8")
        monkeypatch.setattr(cli, "_SYSTEMD_UNIT", unit)
        monkeypatch.setattr(cli.platform, "system", lambda: "Linux")
        monkeypatch.setattr(cli.os, "geteuid", lambda: euid)

    @pytest.mark.parametrize(("euid", "prefix"), [(1000, ["sudo", "-n"]), (0, [])], ids=["user", "root"])
    def test_restarts_via_systemd_when_unit_installed(
        self, euid: int, prefix: list[str], tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self._linux_unit(tmp_path, monkeypatch, euid)
        procs = self._fake_popen(monkeypatch)

        cli._cmd_restart()

        assert procs[0].argv == [*prefix, "systemctl", "restart", "mcp-memory.service"]  # type: ignore[attr-defined]
        assert procs[0].kw["stdin"] == cli.subprocess.DEVNULL  # type: ignore[attr-defined]
        assert procs[0].timeout == cli._SYSTEMD_RESTART_TIMEOUT_SECONDS  # type: ignore[attr-defined]

    def test_names_manual_command_when_systemd_restart_fails(
        self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        self._linux_unit(tmp_path, monkeypatch)
        self._fake_popen(monkeypatch, returncode=1)

        with pytest.raises(SystemExit) as exc_info:
            cli._cmd_restart()

        err = capsys.readouterr().err
        assert exc_info.value.code == 1
        assert "systemctl output" in err
        assert "If sudo needs a password, run: sudo systemctl restart mcp-memory.service" in err
        assert "Check: systemctl status mcp-memory.service" in err

    def test_exits_on_timeout_without_signalling_sudo(
        self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        self._linux_unit(tmp_path, monkeypatch)
        procs = self._fake_popen(monkeypatch, error=cli.subprocess.TimeoutExpired("sudo", 1))

        with pytest.raises(SystemExit) as exc_info:
            cli._cmd_restart()

        assert exc_info.value.code == cli._TIMEOUT_EXIT_CODE
        assert not procs[0].signalled  # type: ignore[attr-defined]
        assert "timed out after" in capsys.readouterr().err

    def test_reports_spawn_failure_without_sudo_hint(
        self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        self._linux_unit(tmp_path, monkeypatch)

        def missing(*_a: object, **_kw: object) -> None:
            raise FileNotFoundError("no sudo")

        monkeypatch.setattr(cli.subprocess, "Popen", missing)
        with pytest.raises(SystemExit) as exc_info:
            cli._cmd_restart()

        assert exc_info.value.code == 1
        assert capsys.readouterr().err == "Error: could not run sudo: no sudo\n"

    def test_reports_when_no_service_installed(
        self,
        tmp_path: cli.Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr(cli, "_LAUNCHD_PLIST", tmp_path / "absent.plist")
        monkeypatch.setattr(cli, "_SYSTEMD_UNIT", tmp_path / "absent.service")
        monkeypatch.setattr(cli.platform, "system", lambda: "Darwin")

        cli._cmd_restart()

        assert "No mcp-memory service installed" in capsys.readouterr().out

    def test_passes_launchd_exit_code_through_without_sudo_hint(
        self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        plist = tmp_path / "com.mcp-memory.plist"
        plist.write_text("", encoding="utf-8")
        monkeypatch.setattr(cli, "_LAUNCHD_PLIST", plist)
        monkeypatch.setattr(cli.platform, "system", lambda: "Darwin")
        monkeypatch.setattr(cli.subprocess, "run", lambda *_a, **_kw: type("R", (), {"returncode": 3})())

        with pytest.raises(SystemExit) as exc_info:
            cli._cmd_restart()
        assert exc_info.value.code == 3
        assert capsys.readouterr().err == "Error: failed to restart mcp-memory service.\n"


class TestInstallAntigravity:
    def test_adds_server_when_not_registered(
        self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        monkeypatch.setattr(cli.Path, "home", classmethod(lambda _cls: tmp_path))
        calls: list[list[str]] = []

        def fake_run(cmd: list[str], *args: object, **kwargs: object) -> object:
            calls.append(cmd)
            if "list" in cmd:
                return type("R", (), {"returncode": 0, "stdout": "other-server"})()
            return type("R", (), {"returncode": 0, "stdout": ""})()

        monkeypatch.setattr(cli.shutil, "which", lambda cmd: "/usr/bin/agy" if cmd == "agy" else None)
        monkeypatch.setattr(cli.subprocess, "run", fake_run)
        monkeypatch.setattr(cli, "resolve_port", lambda: "8000")

        cli._cmd_install_antigravity()

        assert any("add" in cmd and "memory" in cmd for cmd in calls)
        assert "Added memory MCP server to Antigravity" in capsys.readouterr().out

    def test_skips_when_already_configured(
        self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        monkeypatch.setattr(cli.Path, "home", classmethod(lambda _cls: tmp_path))
        calls: list[list[str]] = []

        def fake_run(cmd: list[str], *args: object, **kwargs: object) -> object:
            calls.append(cmd)
            return type("R", (), {"returncode": 0, "stdout": "memory  http  enabled"})()

        monkeypatch.setattr(cli.shutil, "which", lambda cmd: "/usr/bin/agy" if cmd == "agy" else None)
        monkeypatch.setattr(cli.subprocess, "run", fake_run)

        cli._cmd_install_antigravity()

        assert not any("add" in cmd for cmd in calls)
        assert "already configured in Antigravity" in capsys.readouterr().out

    def test_commented_config_keeps_its_servers_without_agy(
        self, tmp_path: cli.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(cli.Path, "home", classmethod(lambda _cls: tmp_path))
        monkeypatch.setattr(cli.shutil, "which", lambda _cmd: None)
        monkeypatch.setattr(cli, "resolve_port", lambda: "8000")
        mcp_path = cli._antigravity_mcp_config_path()
        mcp_path.parent.mkdir(parents=True)
        mcp_path.write_text('// mine\n{"mcpServers": {"github": {"serverUrl": "g"}}}', encoding="utf-8")

        cli._cmd_install_antigravity()

        assert json.loads(mcp_path.read_text(encoding="utf-8"))["mcpServers"] == {
            "github": {"serverUrl": "g"},
            "memory": {"serverUrl": "http://localhost:8000/mcp", "disabled": False},
        }


def test_settings_schema_prints_the_settings_json_schema(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(cli.sys, "argv", ["mcp-memory", "settings", "schema"])
    cli.main()
    schema = json.loads(capsys.readouterr().out)
    assert schema["properties"]["dream_enabled"]["default"] is False
