"""Tests for the idle-time dream curation."""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
import sys
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from mcp_memory import dream, dream_status, server, tool_names
from mcp_memory.config import get_db_path
from mcp_memory.storage import open_writable

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from pathlib import Path

_MODEL = "global.anthropic.claude-haiku-4-5-20251001-v1:0"


@pytest.fixture(autouse=True)
def _no_pi(monkeypatch: pytest.MonkeyPatch) -> None:
    """Hide the pi CLI so the claude backend is selected unless a test installs pi."""
    monkeypatch.setattr(dream, "_pi_bin", lambda: None)


@pytest.fixture(autouse=True)
def _reset_coordinator_state() -> None:
    """Reset the dream status marker and the coordinator state per test."""
    dream_status.clear()
    dream._dream_running = False
    dream._session_holder = None
    dream._session_lines.clear()
    dream._manual_tasks.clear()
    dream._session = dream._SessionState()


def _acoro(value: object) -> object:
    """Return an async no-arg callable that resolves to value (for monkeypatching)."""

    async def _call() -> object:
        return value

    return _call


def _dream_payload(
    result: str,
    *,
    model: str = _MODEL,
    is_error: bool = False,
    metrics: bool = False,
) -> str:
    payload: dict[str, object] = {
        "type": "result",
        "is_error": is_error,
        "result": result,
        "modelUsage": {model: {"inputTokens": 100, "outputTokens": 50}},
    }
    if metrics:
        payload |= {
            "duration_ms": 15200,
            "num_turns": 6,
            "total_cost_usd": 0.09,
            "usage": {
                "input_tokens": 120,
                "output_tokens": 340,
                "cache_read_input_tokens": 9000,
                "cache_creation_input_tokens": 800,
            },
        }
    return json.dumps(payload)


class TestBuildMcpConfig:
    def test_points_only_at_memory_server(self) -> None:
        config = dream.build_mcp_config("http://localhost:3000/mcp")
        assert config == {
            "mcpServers": {
                "memory": {
                    "type": "http",
                    "url": "http://localhost:3000/mcp",
                    "headers": {dream.DREAM_CALLER_HEADER: "1"},
                }
            }
        }


class TestLoadDreamRules:
    def test_joins_installed_rules_and_skill_without_frontmatter(self, tmp_path: Path) -> None:
        (tmp_path / "rules").mkdir()
        (tmp_path / "skills" / "heavy-dream").mkdir(parents=True)
        (tmp_path / "rules" / "memory.md").write_text("WRITE RULE\n")
        (tmp_path / "rules" / "memory-read.md").write_text("READ RULE\n")
        skill = tmp_path / "skills" / "heavy-dream" / "SKILL.md"
        skill.write_text("---\nname: heavy-dream\n---\nHEAVY DREAM SKILL\n")
        rules = dream.load_dream_rules(tmp_path)
        assert rules.endswith("WRITE RULE\n\nREAD RULE\n\nHEAVY DREAM SKILL")
        assert "name: heavy-dream" not in rules

    def test_falls_back_to_the_old_skill_folder(self, tmp_path: Path) -> None:
        (tmp_path / "skills" / "memory-review").mkdir(parents=True)
        (tmp_path / "skills" / "memory-review" / "SKILL.md").write_text("OLD SKILL\n")
        assert dream.load_dream_rules(tmp_path).endswith("OLD SKILL")

    def test_skips_files_that_are_not_installed(self, tmp_path: Path) -> None:
        (tmp_path / "rules").mkdir()
        (tmp_path / "rules" / "memory.md").write_text("WRITE RULE")
        assert dream.load_dream_rules(tmp_path).endswith("WRITE RULE")
        assert dream.load_dream_rules(tmp_path / "missing") == ""


class TestInteractiveHeavyDreamCommand:
    @staticmethod
    def _install(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, pi: str | None, claude: str | None) -> None:
        (tmp_path / "skills" / "heavy-dream").mkdir(parents=True)
        (tmp_path / "skills" / "heavy-dream" / "SKILL.md").write_text("---\nname: heavy-dream\n---\nCHECKLIST\n")
        monkeypatch.setattr(dream, "_pi_bin", lambda: pi)
        monkeypatch.setattr(dream, "_claude_bin", lambda: claude)
        monkeypatch.setattr(dream, "get_pi_agent_dir", lambda: tmp_path)
        monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))

    def test_prefers_pi_and_appends_the_checklist(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        self._install(monkeypatch, tmp_path, "/bin/pi", "/bin/claude")

        command = dream.interactive_heavy_dream_command()

        assert command is not None
        assert command[:3] == ["/bin/pi", "--append-system-prompt", "CHECKLIST"]
        assert "-p" not in command
        assert "ask me whether it is done" in command[-1]

    def test_asks_before_any_change_that_removes_data(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        self._install(monkeypatch, tmp_path, "/bin/pi", None)

        command = dream.interactive_heavy_dream_command()

        assert command is not None
        assert "list each change and wait for my yes. This overrides any checklist step." in command[-1]
        assert "--all-projects --apply" not in command[-1]
        assert "`mcp-memory utils audit --all-projects --propose-plan`" in command[-1]

    def test_falls_back_to_claude(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        self._install(monkeypatch, tmp_path, None, "/bin/claude")

        command = dream.interactive_heavy_dream_command()

        assert command is not None
        assert command[0] == "/bin/claude"

    def test_is_none_without_an_agent(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        self._install(monkeypatch, tmp_path, None, None)

        assert dream.interactive_heavy_dream_command() is None


class TestMemoryToolClassification:
    def test_classification_partitions_every_registered_tool(self) -> None:
        mutating = set(tool_names.MUTATING_TOOLS)
        read_only = set(tool_names.READ_ONLY_TOOLS)
        assert not mutating & read_only
        assert mutating | read_only == {tool.name for tool in asyncio.run(server.mcp.list_tools())}


class TestBuildDreamCommand:
    def test_allows_vote_but_denies_other_mutations(self) -> None:
        command = dream.build_dream_command(
            claude_bin="claude", model=_MODEL, mcp_config_path="/tmp/cfg.json", max_votes=15
        )
        deny_index = command.index("--disallowedTools")
        denied = set(command[deny_index + 1 :])
        assert "mcp__memory__vote" not in denied
        assert "mcp__memory__delete_entity" in denied
        assert "mcp__memory__create_entities" in denied

    def test_still_denies_filesystem_and_web_read_builtins(self) -> None:
        command = dream.build_dream_command(
            claude_bin="claude", model=_MODEL, mcp_config_path="/tmp/cfg.json", max_votes=15
        )
        deny_index = command.index("--disallowedTools")
        denied = set(command[deny_index + 1 :])
        for tool in ("Bash", "Write", "Read", "Grep", "Glob", "WebFetch", "WebSearch"):
            assert tool in denied

    def test_isolates_and_pins_the_spawn(self) -> None:
        command = dream.build_dream_command(
            claude_bin="claude", model=_MODEL, mcp_config_path="/tmp/cfg.json", max_votes=15
        )
        assert "--strict-mcp-config" in command
        assert command[command.index("--model") + 1] == _MODEL
        assert command[command.index("--mcp-config") + 1] == "/tmp/cfg.json"
        assert command[command.index("--output-format") + 1] == "stream-json"
        assert "--verbose" in command

    def test_bare_spawn_drops_builtins_and_passes_memory_permissions(self) -> None:
        command = dream.build_dream_command(claude_bin="claude", model=_MODEL, mcp_config_path="/c.json", max_votes=7)
        assert "--bare" in command
        assert command[command.index("--tools") + 1] == ""
        assert json.loads(command[command.index("--settings") + 1]) == dream.AGENT_SETTINGS

    def test_appends_rules_only_when_present(self) -> None:
        with_rules = dream.build_heavy_dream_command(
            claude_bin="claude", model=_MODEL, mcp_config_path="/c.json", max_ops=5, audit="{}", rules="RULES"
        )
        without = dream.build_heavy_dream_command(
            claude_bin="claude", model=_MODEL, mcp_config_path="/c.json", max_ops=5, audit="{}"
        )
        assert with_rules[with_rules.index("--append-system-prompt") + 1] == "RULES"
        assert "--append-system-prompt" not in without

    def test_prompt_is_downvote_only_and_embeds_the_cap(self) -> None:
        command = dream.build_dream_command(claude_bin="claude", model=_MODEL, mcp_config_path="/c.json", max_votes=7)
        prompt = command[command.index("-p") + 1]
        assert "7" in prompt
        assert "vote" in prompt
        assert "-1" in prompt

    def test_prompt_interpolates_the_gc_downvote_floor(self) -> None:
        command = dream.build_dream_command(claude_bin="claude", model=_MODEL, mcp_config_path="/c.json", max_votes=7)
        prompt = command[command.index("-p") + 1]
        assert "-10" in prompt

    def test_prompt_specifies_a_parseable_audit_format(self) -> None:
        command = dream.build_dream_command(claude_bin="claude", model=_MODEL, mcp_config_path="/c.json", max_votes=7)
        prompt = command[command.index("-p") + 1]
        assert "[project/entity-name] - reason" in prompt
        assert "nothing demoted" in prompt

    def test_ritual_example_line_round_trips_through_parse_operations(self) -> None:
        operations = dream_status.parse_operations("[myproj/task/old-thing] - superseded")
        assert operations == [
            {
                "project": "myproj",
                "name": "task/old-thing",
                "reason": "superseded",
                "action": "demote",
            }
        ]

    def test_light_denies_merge_entities(self) -> None:
        command = dream.build_dream_command(
            claude_bin="claude", model=_MODEL, mcp_config_path="/tmp/cfg.json", max_votes=15
        )
        deny_index = command.index("--disallowedTools")
        denied = set(command[deny_index + 1 :])
        assert "mcp__memory__merge_entities" in denied

    def test_light_allows_vote_but_denies_merge_observations(self) -> None:
        command = dream.build_dream_command(
            claude_bin="claude", model=_MODEL, mcp_config_path="/tmp/cfg.json", max_votes=15
        )
        deny_index = command.index("--disallowedTools")
        denied = set(command[deny_index + 1 :])
        assert "mcp__memory__vote" not in denied
        assert "mcp__memory__merge_observations" in denied

    def test_prompt_permits_observation_demotion(self) -> None:
        command = dream.build_dream_command(claude_bin="claude", model=_MODEL, mcp_config_path="/c.json", max_votes=7)
        prompt = command[command.index("-p") + 1]
        assert "vote" in prompt
        assert "content_hash" in prompt

    def test_ritual_observation_line_round_trips_to_obs_demote(self) -> None:
        operations = dream_status.parse_operations("[myproj/task/a#a1b2c3d4] - observation demoted: stale")
        assert operations[0]["action"] == "obs-demote"
        assert operations[0]["hash"] == "a1b2c3d4"


class TestBuildHeavyDreamCommand:
    def test_allows_reversible_tools_but_denies_edits_and_moves(self) -> None:
        command = dream.build_heavy_dream_command(
            claude_bin="claude", model=_MODEL, mcp_config_path="/tmp/cfg.json", max_ops=10, audit="{}"
        )
        deny_index = command.index("--disallowedTools")
        denied = set(command[deny_index + 1 :])
        assert "mcp__memory__vote" not in denied
        assert "mcp__memory__merge_entities" not in denied
        assert "mcp__memory__delete_entity" not in denied
        assert "mcp__memory__trim_observations_to_outcome" not in denied
        assert "mcp__memory__restore_entity" not in denied
        for tool in ("edit_observation", "set_entity_status", "delete_project", "move_project_entities"):
            assert f"mcp__memory__{tool}" in denied

    def test_still_denies_filesystem_and_web_read_builtins(self) -> None:
        command = dream.build_heavy_dream_command(
            claude_bin="claude", model=_MODEL, mcp_config_path="/tmp/cfg.json", max_ops=10, audit="{}"
        )
        deny_index = command.index("--disallowedTools")
        denied = set(command[deny_index + 1 :])
        for tool in ("Bash", "Write", "Read", "Grep", "Glob", "WebFetch", "WebSearch"):
            assert tool in denied

    def test_isolates_and_pins_the_spawn(self) -> None:
        command = dream.build_heavy_dream_command(
            claude_bin="claude", model=_MODEL, mcp_config_path="/tmp/cfg.json", max_ops=10, audit="{}"
        )
        assert "--strict-mcp-config" in command
        assert command[command.index("--model") + 1] == _MODEL
        assert command[command.index("--mcp-config") + 1] == "/tmp/cfg.json"
        assert command[command.index("--output-format") + 1] == "stream-json"
        assert "--verbose" in command

    def test_prompt_embeds_the_audit_and_guards_deletes_and_trims(self) -> None:
        command = dream.build_heavy_dream_command(
            claude_bin="claude", model=_MODEL, mcp_config_path="/c.json", max_ops=4, audit='{"report":"AUDIT-MARK"}'
        )
        prompt = command[command.index("-p") + 1]
        assert "AUDIT-MARK" in prompt
        assert "Never delete an entity that has live depends-on or implements edges" in prompt
        assert "must_keep_hashes" in prompt
        assert "Emit only these lines" in prompt

    def test_prompt_covers_merge_and_downvote_and_embeds_the_cap(self) -> None:
        command = dream.build_heavy_dream_command(
            claude_bin="claude", model=_MODEL, mcp_config_path="/c.json", max_ops=4, audit="{}"
        )
        prompt = command[command.index("-p") + 1]
        assert "4" in prompt
        assert "merge_entities" in prompt
        assert "same project" in prompt
        assert "vote" in prompt

    def test_prompt_interpolates_the_gc_downvote_floor(self) -> None:
        command = dream.build_heavy_dream_command(
            claude_bin="claude", model=_MODEL, mcp_config_path="/c.json", max_ops=4, audit="{}"
        )
        prompt = command[command.index("-p") + 1]
        assert "-10" in prompt

    def test_prompt_specifies_a_parseable_audit_format(self) -> None:
        command = dream.build_heavy_dream_command(
            claude_bin="claude", model=_MODEL, mcp_config_path="/c.json", max_ops=4, audit="{}"
        )
        prompt = command[command.index("-p") + 1]
        assert "[project/entity-name] - action reason" in prompt
        assert "nothing changed" in prompt

    def test_merge_audit_line_round_trips_through_parse_operations(self) -> None:
        operations = dream_status.parse_operations("[myproj/task/old] - merged into task/new")
        assert operations == [
            {
                "project": "myproj",
                "name": "task/old",
                "reason": "merged into task/new",
                "action": "merge",
            }
        ]

    def test_heavy_allows_observation_vote_and_merge(self) -> None:
        command = dream.build_heavy_dream_command(
            claude_bin="claude", model=_MODEL, mcp_config_path="/tmp/cfg.json", max_ops=10, audit="{}"
        )
        deny_index = command.index("--disallowedTools")
        denied = set(command[deny_index + 1 :])
        assert "mcp__memory__vote" not in denied
        assert "mcp__memory__merge_observations" not in denied

    def test_prompt_permits_observation_ops(self) -> None:
        command = dream.build_heavy_dream_command(
            claude_bin="claude", model=_MODEL, mcp_config_path="/c.json", max_ops=4, audit="{}"
        )
        prompt = command[command.index("-p") + 1]
        assert "vote" in prompt
        assert "merge_observations" in prompt
        assert "content_hash" in prompt

    def test_obs_merge_audit_line_round_trips(self) -> None:
        operations = dream_status.parse_operations(
            "[myproj/task/a#a1b2c3d4] - merged observation into #deadbeef: duplicate"
        )
        assert operations[0]["action"] == "obs-merge"
        assert operations[0]["hash"] == "a1b2c3d4"


def _threshold_spec(name: str, threshold: float) -> dream.TierSpec:
    """Build a TierSpec whose only meaningful field is its idle threshold."""
    return dream.TierSpec(
        name=name,
        enabled_getter=lambda: True,
        idle_getter=lambda: threshold,
        poll_getter=lambda: 1.0,
        run_pass=_acoro("audit"),  # type: ignore[arg-type]
    )


class TestDueTiers:
    """The pure decision function: which tiers should fire for a (now, idle) sample."""

    _LIGHT = _threshold_spec("light", 1800.0)
    _HEAVY = _threshold_spec("heavy", 5400.0)

    def test_no_tier_is_due_below_the_smallest_threshold(self) -> None:
        state = dream._SessionState()
        due = dream._due_tiers(state, now=100_000.0, idle=100.0, tiers=[self._LIGHT, self._HEAVY])
        assert due == []
        assert state.anchor is None  # no session established while still active

    def test_establishes_session_and_fires_light_at_its_threshold(self) -> None:
        state = dream._SessionState()
        due = dream._due_tiers(state, now=100_000.0, idle=1800.0, tiers=[self._LIGHT, self._HEAVY])
        assert [spec.name for spec in due] == ["light"]
        assert state.anchor == 100_000.0 - 1800.0  # back-dated to the true session start

    def test_does_not_refire_a_tier_already_fired_this_session(self) -> None:
        state = dream._SessionState(anchor=98_200.0, fired={"light"}, last_pass_end=100_000.0)
        due = dream._due_tiers(state, now=101_800.0, idle=3600.0, tiers=[self._LIGHT, self._HEAVY])
        assert due == []  # light fired; heavy not yet due (genuine idle 3600 < 5400)

    def test_heavy_fires_later_in_the_same_session(self) -> None:
        # Light already fired; the idle clock has climbed to the heavy threshold.
        state = dream._SessionState(anchor=98_200.0, fired={"light"}, last_pass_end=100_000.0)
        due = dream._due_tiers(state, now=103_600.0, idle=5400.0, tiers=[self._LIGHT, self._HEAVY])
        assert [spec.name for spec in due] == ["heavy"]

    def test_returns_due_tiers_ascending_by_threshold(self) -> None:
        state = dream._SessionState()
        due = dream._due_tiers(state, now=100_000.0, idle=9000.0, tiers=[self._HEAVY, self._LIGHT])
        assert [spec.name for spec in due] == ["light", "heavy"]

    def test_user_activity_ends_the_session_and_rearms(self) -> None:
        # Both tiers fired; then a marker touch well after our last pass = the user
        # returned. The session resets, so a fresh idle window can fire them again.
        state = dream._SessionState(anchor=98_200.0, fired={"light", "heavy"}, last_pass_end=100_000.0)
        due = dream._due_tiers(state, now=200_000.0, idle=50.0, tiers=[self._LIGHT, self._HEAVY])
        assert due == []  # just-active, nothing due yet
        assert state.anchor is None
        assert state.fired == set()
        # The clock climbs again in the new session: light fires once more.
        due = dream._due_tiers(state, now=205_000.0, idle=1800.0, tiers=[self._LIGHT, self._HEAVY])
        assert [spec.name for spec in due] == ["light"]

    def test_a_self_caused_marker_reset_does_not_end_the_session(self) -> None:
        # The dream's own tool calls reset the marker, but its implied activity is at
        # or before our last pass, so it must NOT be read as the user returning.
        state = dream._SessionState(anchor=98_200.0, fired={"light"}, last_pass_end=100_050.0)
        due = dream._due_tiers(state, now=103_600.0, idle=5400.0, tiers=[self._LIGHT, self._HEAVY])
        assert state.anchor == 98_200.0  # session intact
        assert [spec.name for spec in due] == ["heavy"]


class TestCoordinatorTick:
    @staticmethod
    def _wire(
        monkeypatch: pytest.MonkeyPatch,
        *,
        idle: float | None,
        now: float,
        tiers: list[dream.TierSpec],
    ) -> None:
        monkeypatch.setattr(dream.activity, "idle_seconds", lambda: idle)
        monkeypatch.setattr(dream, "time", SimpleNamespace(monotonic=lambda: now))
        monkeypatch.setattr(dream, "_enabled_tiers", lambda: tiers)
        monkeypatch.setattr(dream.dream_status, "record_pass_start", lambda _tier: None)
        monkeypatch.setattr(dream.dream_status, "record_pass", lambda *_a, **_k: None)

    @staticmethod
    def _run_spec(name: str, threshold: float, runs: list[str]) -> dream.TierSpec:
        async def fake_pass() -> str:
            runs.append(name)
            return "nothing demoted"

        return dream.TierSpec(
            name=name,
            enabled_getter=lambda: True,
            idle_getter=lambda: threshold,
            poll_getter=lambda: 1.0,
            run_pass=fake_pass,
        )

    def test_light_fires_once_then_not_again_while_idle(self, monkeypatch: pytest.MonkeyPatch) -> None:
        runs: list[str] = []
        light = self._run_spec("light", 1800.0, runs)
        self._wire(monkeypatch, idle=1800.0, now=100_000.0, tiers=[light])
        asyncio.run(dream._coordinator_tick())
        assert runs == ["light"]
        # Still idle a poll later - the tier has fired this session, so it holds off.
        monkeypatch.setattr(dream.activity, "idle_seconds", lambda: 2100.0)
        monkeypatch.setattr(dream, "time", SimpleNamespace(monotonic=lambda: 100_300.0))
        asyncio.run(dream._coordinator_tick())
        assert runs == ["light"]

    def test_heavy_fires_once_at_its_threshold(self, monkeypatch: pytest.MonkeyPatch) -> None:
        runs: list[str] = []
        heavy = self._run_spec("heavy", 5400.0, runs)
        self._wire(monkeypatch, idle=5400.0, now=100_000.0, tiers=[heavy])
        asyncio.run(dream._coordinator_tick())
        assert runs == ["heavy"]

    def test_light_then_heavy_fire_in_the_same_idle_session(self, monkeypatch: pytest.MonkeyPatch) -> None:
        runs: list[str] = []
        light = self._run_spec("light", 1800.0, runs)
        heavy = self._run_spec("heavy", 5400.0, runs)
        # Light fires first at 30 min idle.
        self._wire(monkeypatch, idle=1800.0, now=100_000.0, tiers=[light, heavy])
        asyncio.run(dream._coordinator_tick())
        # The clock climbs to 90 min in the SAME session; heavy fires, light does not re-fire.
        monkeypatch.setattr(dream.activity, "idle_seconds", lambda: 5400.0)
        monkeypatch.setattr(dream, "time", SimpleNamespace(monotonic=lambda: 103_600.0))
        asyncio.run(dream._coordinator_tick())
        assert runs == ["light", "heavy"]

    def test_does_not_fire_when_the_guard_is_held(self, monkeypatch: pytest.MonkeyPatch) -> None:
        runs: list[str] = []
        light = self._run_spec("light", 1800.0, runs)
        self._wire(monkeypatch, idle=1800.0, now=100_000.0, tiers=[light])
        monkeypatch.setattr(dream, "_dream_running", True)
        asyncio.run(dream._coordinator_tick())
        assert runs == []
        assert "light" not in dream._session.fired  # unclaimed tier retries next poll

    def test_user_activity_rearms_a_fired_tier(self, monkeypatch: pytest.MonkeyPatch) -> None:
        runs: list[str] = []
        light = self._run_spec("light", 1800.0, runs)
        self._wire(monkeypatch, idle=1800.0, now=100_000.0, tiers=[light])
        asyncio.run(dream._coordinator_tick())
        assert runs == ["light"]
        # The user returns (marker touched well after our pass), then goes idle again.
        monkeypatch.setattr(dream.activity, "idle_seconds", lambda: 50.0)
        monkeypatch.setattr(dream, "time", SimpleNamespace(monotonic=lambda: 200_000.0))
        asyncio.run(dream._coordinator_tick())
        monkeypatch.setattr(dream.activity, "idle_seconds", lambda: 1800.0)
        monkeypatch.setattr(dream, "time", SimpleNamespace(monotonic=lambda: 205_000.0))
        asyncio.run(dream._coordinator_tick())
        assert runs == ["light", "light"]


def _tier_spec(name: str, run_pass: Callable[[], Awaitable[str]]) -> dream.TierSpec:
    """Build a minimal TierSpec whose gates are irrelevant (guard tests call it directly)."""
    return dream.TierSpec(
        name=name,
        enabled_getter=lambda: True,
        idle_getter=lambda: 0.0,
        poll_getter=lambda: 0.0,
        run_pass=run_pass,
    )


class TestRunGuarded:
    def test_runs_and_records_when_free(self, monkeypatch: pytest.MonkeyPatch) -> None:
        recorded: list[tuple[str, bool, str]] = []
        monkeypatch.setattr(
            dream.dream_status,
            "record_pass",
            lambda audit, *, ok, tier="light", **_: recorded.append((audit, ok, tier)),
        )
        spec = _tier_spec("light", _acoro("[p/task/x] - stale"))  # type: ignore[arg-type]
        assert asyncio.run(dream._run_guarded(spec)) is True
        assert recorded == [("[p/task/x] - stale", True, "light")]
        assert dream._dream_running is False  # slot released after the run

    def test_skips_when_already_running(self, monkeypatch: pytest.MonkeyPatch) -> None:
        passes: list[str] = []

        async def fake_pass() -> str:
            passes.append("ran")
            return "audit"

        monkeypatch.setattr(dream, "_dream_running", True)
        spec = _tier_spec("light", fake_pass)
        assert asyncio.run(dream._run_guarded(spec)) is False
        assert passes == []

    def test_releases_the_slot_even_when_the_pass_raises(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(dream.dream_status, "record_pass", lambda *_args, **_kwargs: None)

        async def boom() -> str:
            raise RuntimeError("boom")

        spec = _tier_spec("heavy", boom)
        assert asyncio.run(dream._run_guarded(spec)) is True
        assert dream._dream_running is False

    def test_stamps_last_pass_end_on_the_session(self, monkeypatch: pytest.MonkeyPatch) -> None:
        # last_pass_end is what lets the coordinator attribute a marker reset to the
        # dream itself; it must be stamped at the end of every claimed pass.
        monkeypatch.setattr(dream.dream_status, "record_pass", lambda *_args, **_kwargs: None)
        monkeypatch.setattr(dream, "time", SimpleNamespace(monotonic=lambda: 123_456.0))
        spec = _tier_spec("light", _acoro("nothing demoted"))  # type: ignore[arg-type]
        asyncio.run(dream._run_guarded(spec))
        assert dream._session.last_pass_end == 123_456.0


class TestTriggerDream:
    def test_unknown_tier_is_rejected(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(dream, "_claude_bin", lambda: "/usr/bin/claude")
        result = dream.trigger_dream("bogus")
        assert result == {"started": False, "reason": "unknown tier"}

    def test_missing_claude_is_rejected(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(dream, "_claude_bin", lambda: None)
        result = dream.trigger_dream("light")
        assert result == {"started": False, "reason": "pi CLI not found and claude CLI not found"}

    def test_already_running_is_rejected(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(dream, "_claude_bin", lambda: "/usr/bin/claude")
        monkeypatch.setattr(dream, "_dream_running", True)
        result = dream.trigger_dream("light")
        assert result == {"started": False, "reason": "already running"}

    def test_starts_a_background_pass_regardless_of_enabled_flag(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(dream, "_claude_bin", lambda: "/usr/bin/claude")
        monkeypatch.setattr(dream, "get_dream_enabled", lambda: False)
        passes: list[str] = []

        async def fake_pass() -> str:
            passes.append("ran")
            return "nothing demoted"

        monkeypatch.setattr(dream, "run_dream_pass", fake_pass)
        monkeypatch.setattr(dream.dream_status, "record_pass", lambda *_a, **_k: None)
        monkeypatch.setattr(dream.dream_status, "record_pass_start", lambda _tier: None)

        async def drive() -> dict[str, object]:
            result = dream.trigger_dream("light")
            await asyncio.gather(*dream._manual_tasks)
            return result

        result = asyncio.run(drive())
        assert result == {"started": True}
        assert passes == ["ran"]

    def test_starts_a_heavy_pass_with_the_heavy_tier_off(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(dream, "_pi_bin", lambda: None)
        monkeypatch.setattr(dream, "_claude_bin", lambda: "/usr/bin/claude")
        monkeypatch.setattr(dream, "get_dream_heavy_enabled", lambda: False)
        passes: list[str] = []

        async def fake_heavy_pass() -> str:
            passes.append("heavy")
            return "done"

        monkeypatch.setattr(dream, "run_heavy_dream_pass", fake_heavy_pass)
        monkeypatch.setattr(dream.dream_status, "record_pass", lambda *_a, **_k: None)
        monkeypatch.setattr(dream.dream_status, "record_pass_start", lambda _tier: None)

        async def drive() -> dict[str, object]:
            result = dream.trigger_dream("heavy")
            await asyncio.gather(*dream._manual_tasks)
            return result

        assert asyncio.run(drive()) == {"started": True}
        assert passes == ["heavy"]


class TestCoordinatorLoop:
    def test_cancels_cleanly_and_ticks(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(dream, "get_dream_enabled", lambda: True)
        monkeypatch.setattr(dream, "get_dream_heavy_enabled", lambda: False)
        monkeypatch.setattr(dream, "get_dream_poll_seconds", lambda: 0.0)
        monkeypatch.setattr(dream.dream_status, "record_startup", lambda **_kwargs: None)
        ticks: list[bool] = []

        async def fake_tick() -> None:
            ticks.append(True)

        monkeypatch.setattr(dream, "_coordinator_tick", fake_tick)

        async def drive() -> None:
            task = asyncio.create_task(dream._coordinator_loop())
            await asyncio.sleep(0.05)
            task.cancel()
            await task

        with pytest.raises(asyncio.CancelledError):
            asyncio.run(drive())
        assert ticks  # the loop ran at least one tick before cancellation

    def test_records_no_startup_snapshot(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(dream, "get_dream_enabled", lambda: True)
        monkeypatch.setattr(dream, "get_dream_heavy_enabled", lambda: True)
        recorded: list[dict[str, object]] = []
        monkeypatch.setattr(dream.dream_status, "record_startup", lambda **kwargs: recorded.append(kwargs))

        async def fake_tick() -> None:
            pass

        monkeypatch.setattr(dream, "_coordinator_tick", fake_tick)

        async def drive() -> None:
            task = asyncio.create_task(dream._coordinator_loop())
            await asyncio.sleep(0.05)
            task.cancel()
            await task

        with pytest.raises(asyncio.CancelledError):
            asyncio.run(drive())
        assert recorded == []


class TestStartCoordinator:
    @staticmethod
    def _start(monkeypatch: pytest.MonkeyPatch, *, light: bool, heavy: bool, claude: bool) -> list[str]:
        started: list[str] = []

        async def fake_loop() -> None:
            started.append("coordinating")
            await asyncio.sleep(3600)

        monkeypatch.setattr(dream, "get_dream_enabled", lambda: light)
        monkeypatch.setattr(dream, "get_dream_heavy_enabled", lambda: heavy)
        monkeypatch.setattr(dream.shutil, "which", lambda _: "/usr/bin/claude" if claude else None)
        monkeypatch.setattr(dream, "_coordinator_loop", fake_loop)

        async def drive() -> None:
            task = dream.start_coordinator()
            await asyncio.sleep(0.02)
            if task is not None:
                task.cancel()

        asyncio.run(drive())
        return started

    def test_starts_coordinator_when_a_tier_is_enabled(self, monkeypatch: pytest.MonkeyPatch) -> None:
        assert self._start(monkeypatch, light=True, heavy=False, claude=True) == ["coordinating"]

    def test_starts_coordinator_when_only_heavy_enabled(self, monkeypatch: pytest.MonkeyPatch) -> None:
        assert self._start(monkeypatch, light=False, heavy=True, claude=True) == ["coordinating"]

    def test_no_coordinator_when_all_tiers_disabled(self, monkeypatch: pytest.MonkeyPatch) -> None:
        assert self._start(monkeypatch, light=False, heavy=False, claude=True) == []

    def test_no_coordinator_when_claude_missing(self, monkeypatch: pytest.MonkeyPatch) -> None:
        assert self._start(monkeypatch, light=True, heavy=True, claude=False) == []

    def test_records_dream_startup_for_both_tiers(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(dream, "get_dream_enabled", lambda: True)
        monkeypatch.setattr(dream, "get_dream_heavy_enabled", lambda: False)
        monkeypatch.setattr(dream, "get_dream_idle_seconds", lambda: 1800.0)
        monkeypatch.setattr(dream, "get_dream_poll_seconds", lambda: 300.0)
        monkeypatch.setattr(dream, "get_dream_heavy_idle_seconds", lambda: 5400.0)
        monkeypatch.setattr(dream, "get_dream_heavy_poll_seconds", lambda: 900.0)
        monkeypatch.setattr(dream.shutil, "which", lambda _: None)
        recorded: list[dict[str, object]] = []
        monkeypatch.setattr(dream.dream_status, "record_startup", lambda **kwargs: recorded.append(kwargs))
        assert dream.start_coordinator() is None
        assert recorded == [
            {
                "tier": "light",
                "enabled": True,
                "idle_threshold_seconds": 1800.0,
                "poll_seconds": 300.0,
            },
            {
                "tier": "heavy",
                "enabled": False,
                "idle_threshold_seconds": 5400.0,
                "poll_seconds": 900.0,
            },
            {
                "tier": "distill",
                "enabled": False,
                "idle_threshold_seconds": 1800.0,
                "poll_seconds": 300.0,
            },
        ]


class TestSpawnEnv:
    def test_isolates_config_dir_from_user_hooks(self) -> None:
        env = dream.build_spawn_env("/tmp/iso", base_env={"PATH": "/bin", "AWS_PROFILE": "x"})
        assert env["CLAUDE_CONFIG_DIR"] == "/tmp/iso"
        assert env["MCP_TIMEOUT"] == "30000"
        assert env["PATH"] == "/bin"
        assert env["AWS_PROFILE"] == "x"

    def test_disables_tool_search(self) -> None:
        env = dream.build_spawn_env("/tmp/iso", base_env={"PATH": "/bin"})
        assert env["ENABLE_TOOL_SEARCH"] == "false"

    def test_isolated_settings_preapprove_memory_without_hooks(self) -> None:
        settings = dream.AGENT_SETTINGS
        permissions = cast("dict[str, list[str]]", settings["permissions"])
        assert "mcp__memory__*" in permissions["allow"]
        assert "hooks" not in settings


class TestParseDreamResult:
    def test_returns_distilled_findings(self) -> None:
        stdout = _dream_payload("- Billing owned by team [bre/feature-billing]")
        result = dream.parse_dream_result(stdout, expected_model=_MODEL)
        assert result["text"] == "- Billing owned by team [bre/feature-billing]"
        assert result["ok"] is True

    def test_extracts_metrics_when_present(self) -> None:
        stdout = _dream_payload("- finding", metrics=True)
        result = dream.parse_dream_result(stdout, expected_model=_MODEL)
        assert result["duration_ms"] == 15200
        assert result["num_turns"] == 6
        assert result["cost_usd"] == 0.09
        assert result["input_tokens"] == 120
        assert result["output_tokens"] == 340
        assert result["cache_read_tokens"] == 9000
        assert result["cache_creation_tokens"] == 800

    def test_metrics_default_to_none_when_absent(self) -> None:
        stdout = _dream_payload("- finding")
        result = dream.parse_dream_result(stdout, expected_model=_MODEL)
        assert result["duration_ms"] is None
        assert result["num_turns"] is None
        assert result["cost_usd"] is None
        assert result["input_tokens"] is None

    def test_rejects_unexpected_model(self) -> None:
        stdout = _dream_payload("- finding", model="global.anthropic.claude-opus-4-8-v1:0")
        with pytest.raises(RuntimeError, match="unexpected model"):
            dream.parse_dream_result(stdout, expected_model=_MODEL)
        with pytest.raises(RuntimeError, match="unexpected model"):
            dream.parse_dream_result(_dream_payload("x", model="claude-opus-5-5"), expected_model="claude-opus-5")

    def test_rejects_error_payload(self) -> None:
        stdout = _dream_payload("boom", is_error=True)
        with pytest.raises(RuntimeError, match="error"):
            dream.parse_dream_result(stdout, expected_model=_MODEL)

    def test_rejects_malformed_output(self) -> None:
        with pytest.raises(RuntimeError, match="malformed"):
            dream.parse_dream_result("not json", expected_model=_MODEL)

    def test_rejects_empty_result(self) -> None:
        with pytest.raises(RuntimeError, match="no findings"):
            dream.parse_dream_result(_dream_payload("   "), expected_model=_MODEL)


def _assistant_tool_call(name: str, tool_input: dict[str, object]) -> str:
    block = {"type": "tool_use", "name": name, "input": tool_input}
    return json.dumps({"type": "assistant", "message": {"content": [block]}})


class TestStreamParsing:
    def test_result_is_taken_from_the_last_line_of_the_stream(self) -> None:
        stream = "\n".join([
            json.dumps({"type": "system"}),
            _assistant_tool_call("mcp__memory__vote", {}),
            _dream_payload("- done", metrics=True),
        ])
        result = dream.parse_dream_result(stream, expected_model=_MODEL)
        assert result["text"] == "- done"
        assert result["num_turns"] == 6

    def test_stream_without_a_result_is_malformed(self) -> None:
        with pytest.raises(RuntimeError, match="malformed"):
            dream.parse_dream_result(json.dumps({"type": "system"}), expected_model=_MODEL)


class TestSpawnProgress:
    @staticmethod
    def _spawn(lines: list[str], *, timeout: float = 10) -> str:
        script = "import sys\nfor line in sys.argv[1:]: print(line, flush=True)"
        return asyncio.run(dream._spawn_agent([sys.executable, "-c", script, *lines], timeout=timeout))

    def test_mutating_memory_calls_are_recorded_with_short_args(self) -> None:
        dream_status.clear()
        dream_status.record_pass_start("heavy")
        self._spawn([
            _assistant_tool_call("mcp__memory__merge_entities", {"project": "p", "source": "a", "target": "b"}),
            _assistant_tool_call("mcp__memory__vote", {"project": "p", "name": "x" * 80, "value": -1}),
        ])
        status = dream_status.read_status()
        assert status is not None
        calls = status["progress"]["calls"]
        assert calls[0] == "merge_entities p a b"
        assert calls[1].startswith("vote p xxx")
        assert len(calls[1]) < 80

    def test_observation_text_is_never_recorded(self) -> None:
        dream_status.clear()
        dream_status.record_pass_start("heavy")
        self._spawn([
            _assistant_tool_call(
                "mcp__memory__vote", {"project": "p", "name": "e", "vote": -1, "observation": "secret observation text"}
            ),
            _assistant_tool_call(
                "mcp__memory__edit_observation",
                {
                    "project": "p",
                    "entityName": "e",
                    "observationHash": "ab12",
                    "newText": "secret new",
                    "oldText": "secret old",
                },
            ),
        ])
        status = dream_status.read_status()
        assert status is not None
        assert status["progress"]["calls"] == ["vote p e -1", "edit_observation p e ab12"]

    def test_the_session_shows_the_agent_text_and_every_tool_call(self) -> None:
        self._spawn([
            _pi_message("Looking for duplicates."),
            json.dumps({"type": "tool_execution_start", "toolName": "mcp__memory__search_nodes", "args": {"q": "x"}}),
            json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": "Merging."}]}}),
            _assistant_tool_call("mcp__memory__merge_entities", {"project": "p", "source": "a", "target": "b"}),
            _pi_message(""),
            "not json",
        ])
        assert dream.session_lines(1) == ["> search_nodes x", "Merging.", "> merge_entities p a b"]

    def test_a_session_claim_holds_the_slot_until_released(self) -> None:
        claimed = dream.claim_for_session(os.getpid())
        assert claimed["started"]
        assert not dream._claim_dream()
        assert dream.claim_for_session(os.getpid())["reason"] == "already running"

        dream.release_session(str(claimed["token"]))

        assert dream._claim_dream()

    def test_a_session_claim_returns_a_new_random_token(self) -> None:
        first = dream.claim_for_session(os.getpid())["token"]
        dream.release_session(str(first))
        second = dream.claim_for_session(os.getpid())["token"]

        assert isinstance(first, str)
        assert len(first) >= 32
        assert first != second

    def test_a_session_claim_is_refused_while_a_pass_runs(self) -> None:
        assert dream._claim_dream()

        assert dream.claim_for_session(os.getpid()) == {"started": False, "reason": "already running"}

    def test_a_dead_session_holder_frees_the_slot(self, monkeypatch: pytest.MonkeyPatch) -> None:
        assert dream.claim_for_session(12345)["started"]
        monkeypatch.setattr(dream, "_pid_alive", lambda pid: pid != 12345)

        assert dream._claim_dream()

    def test_releasing_with_a_wrong_token_keeps_the_slot(self) -> None:
        assert dream.claim_for_session(os.getpid())["started"]

        dream.release_session("not-the-token")

        assert not dream._claim_dream()

    @pytest.mark.parametrize("token", ["t\u00f6ken", "\ud800"])
    def test_releasing_with_a_non_ascii_token_keeps_the_slot(self, token: str) -> None:
        assert dream.claim_for_session(os.getpid())["started"]

        dream.release_session(token)

        assert not dream._claim_dream()

    def test_a_dead_session_holder_frees_the_slot_on_a_status_read(self, monkeypatch: pytest.MonkeyPatch) -> None:
        assert dream.claim_for_session(12345)["started"]
        monkeypatch.setattr(dream, "_pid_alive", lambda pid: pid != 12345)

        dream.free_stale_session()

        assert dream._dream_running is False

    @pytest.mark.parametrize("pid", [2**70, -(2**70)])
    def test_an_out_of_range_pid_is_not_alive(self, pid: int) -> None:
        assert dream._pid_alive(pid) is False

    def test_claiming_a_new_pass_clears_the_session(self) -> None:
        self._spawn([_pi_message("old pass")])
        assert dream._claim_dream()
        assert dream.session_lines(0) == []

    def test_reads_are_counted_and_foreign_tools_ignored(self) -> None:
        dream_status.clear()
        dream_status.record_pass_start("heavy")
        self._spawn([
            _assistant_tool_call("mcp__memory__search_nodes", {"query": "q"}),
            _assistant_tool_call("Bash", {"command": "ls"}),
            "not json",
        ])
        status = dream_status.read_status()
        assert status is not None
        assert (status["progress"]["reads"], status["progress"]["calls"]) == (1, [])

    def test_turns_are_counted_from_claude_messages_and_pi_turn_starts(self) -> None:
        dream_status.clear()
        dream_status.record_pass_start("heavy")
        self._spawn([
            json.dumps({"type": "assistant", "message": {"id": "m1", "content": [{"type": "text", "text": "hi"}]}}),
            json.dumps({"type": "assistant", "message": {"id": "m1", "content": []}}),
            json.dumps({"type": "assistant", "message": {"id": "m2", "content": []}}),
            json.dumps({"type": "turn_start"}),
        ])
        status = dream_status.read_status()
        assert status is not None
        assert status["progress"]["turns"] == 3

    def test_times_out_a_silent_agent(self) -> None:
        script = "import time; time.sleep(30)"
        with pytest.raises(RuntimeError, match="timed out"):
            asyncio.run(dream._spawn_agent([sys.executable, "-c", script], timeout=0.5))


class TestTranscripts:
    @staticmethod
    def _run(script: str, *, heavy: bool = True, timeout: float = 10) -> tuple[dream.SpawnResult, dream.PassSpec]:
        spec = dream.PassSpec(heavy=heavy, limit=5, timeout=timeout)
        result = asyncio.run(
            dream._run_isolated_agent(
                lambda claude_bin, _config, _bare: [claude_bin, "-c", script],
                claude_bin=sys.executable,
                model=_MODEL,
                spec=spec,
            )
        )
        return result, spec

    @staticmethod
    def _saved(tier: str) -> list[Path]:
        return sorted((get_db_path().parent / "backups").glob(f"dream-{tier}-*.jsonl"))

    def test_saves_the_prompt_and_stream_of_a_finished_pass(self) -> None:
        result, spec = self._run(f"print({_dream_payload('- done')!r})", heavy=False)

        assert result["ok"]
        (saved,) = self._saved("light")
        first, second = saved.read_text().splitlines()
        assert json.loads(first) == {"type": "dream_prompt", "prompt": spec.prompt}
        assert json.loads(second)["type"] == "result"

    def test_keeps_the_partial_stream_when_the_agent_times_out(self) -> None:
        script = "import time; print('partial line', flush=True); time.sleep(30)"

        result, _ = self._run(script, timeout=1)

        assert not result["ok"]
        (saved,) = self._saved("heavy")
        assert saved.read_text().splitlines()[1:] == ["partial line"]

    def test_saves_nothing_when_backups_are_disabled(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("MCP_MEMORY_BACKUP_ENABLED", "false")

        self._run("print('x')")

        assert not self._saved("heavy")


class TestRunDreamPass:
    def test_returns_audit_summary_end_to_end(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(dream.shutil, "which", lambda _: "/usr/bin/claude")
        monkeypatch.setattr(dream, "get_dream_model", lambda: _MODEL)

        captured: dict[str, object] = {}

        async def fake_spawn(
            command: list[str],
            *,
            env: dict[str, str] | None = None,
            timeout: float = 0,
            transcript: list[str] | None = None,
        ) -> str:
            captured["command"] = command
            return _dream_payload("- demoted [mcp-memory/task/old]: superseded")

        monkeypatch.setattr(dream, "_spawn_agent", fake_spawn)
        result = asyncio.run(dream.run_dream_pass())
        assert result == "- demoted [mcp-memory/task/old]: superseded"
        command = captured["command"]
        assert isinstance(command, list)
        assert "mcp__memory__vote" not in command

    def test_retries_without_bare_when_authentication_fails(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(dream.shutil, "which", lambda _: "/usr/bin/claude")
        monkeypatch.setattr(dream, "get_dream_model", lambda: _MODEL)
        commands: list[list[str]] = []

        async def fake_spawn(
            command: list[str],
            *,
            env: dict[str, str] | None = None,
            timeout: float = 0,
            transcript: list[str] | None = None,
        ) -> str:
            commands.append(command)
            if "--bare" in command:
                raise dream.DreamAuthError("dream agent failed to authenticate")
            return _dream_payload("- demoted [mcp-memory/task/old]: superseded")

        monkeypatch.setattr(dream, "_spawn_agent", fake_spawn)
        result = asyncio.run(dream.run_dream_pass())
        assert result == "- demoted [mcp-memory/task/old]: superseded"
        assert len(commands) == 2
        assert "--bare" not in commands[1]
        assert commands[1][commands[1].index("--tools") + 1] == ""

    def test_reports_missing_claude_cli(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(dream.shutil, "which", lambda _: None)
        result = asyncio.run(dream.run_dream_pass())
        assert "claude CLI not found" in result

    def test_rejects_unexpected_model(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(dream.shutil, "which", lambda _: "/usr/bin/claude")
        monkeypatch.setattr(dream, "get_dream_model", lambda: _MODEL)

        async def fake_spawn(
            command: list[str],
            *,
            env: dict[str, str] | None = None,
            timeout: float = 0,
            transcript: list[str] | None = None,
        ) -> str:
            return _dream_payload("- x", model="global.anthropic.claude-opus-4-8-v1:0")

        monkeypatch.setattr(dream, "_spawn_agent", fake_spawn)
        result = asyncio.run(dream.run_dream_pass())
        assert "unexpected model" in result


class TestFailedAgentLogging:
    def test_logs_stderr_but_keeps_result_generic(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        fake_bin = tmp_path / "claude"
        fake_bin.write_text("#!/bin/sh\necho boom-detail >&2\nexit 1\n")
        fake_bin.chmod(0o755)
        monkeypatch.setattr(dream.shutil, "which", lambda _: str(fake_bin))
        monkeypatch.setattr(dream, "get_dream_model", lambda: _MODEL)
        with caplog.at_level("ERROR", logger="mcp-memory"):
            result = asyncio.run(dream.run_dream_pass())
        assert result == "dream agent exited with an error"
        assert "boom-detail" in caplog.text
        assert "exited 1" in caplog.text

    def test_classifies_a_failed_login_as_an_authentication_failure(self, tmp_path: Path) -> None:
        fake_bin = tmp_path / "claude"
        fake_bin.write_text("#!/bin/sh\necho 'Not logged in' >&2\nexit 1\n")
        fake_bin.chmod(0o755)
        with pytest.raises(dream.DreamAuthError):
            asyncio.run(dream._spawn_agent([str(fake_bin)], timeout=10))

    def test_agent_text_mentioning_a_login_is_not_an_authentication_failure(self, tmp_path: Path) -> None:
        fake_bin = tmp_path / "claude"
        fake_bin.write_text('#!/bin/sh\necho \'{"type":"assistant","text":"Not logged in"}\'\nexit 1\n')
        fake_bin.chmod(0o755)
        with pytest.raises(RuntimeError) as raised:
            asyncio.run(dream._spawn_agent([str(fake_bin)], timeout=10))
        assert not isinstance(raised.value, dream.DreamAuthError)

    def test_logs_agent_output_when_the_agent_reports_an_error_after_a_clean_exit(
        self, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
    ) -> None:
        monkeypatch.setattr(dream.shutil, "which", lambda _: "/usr/bin/claude")
        monkeypatch.setattr(dream, "get_dream_model", lambda: _MODEL)

        async def fake_spawn(
            command: list[str],
            *,
            env: dict[str, str] | None = None,
            timeout: float = 0,
            transcript: list[str] | None = None,
        ) -> str:
            return _dream_payload("agent-failure-detail", is_error=True)

        monkeypatch.setattr(dream, "_spawn_agent", fake_spawn)
        with caplog.at_level("ERROR", logger="mcp-memory"):
            result = asyncio.run(dream.run_dream_pass())
        assert result == "dream agent reported an error"
        assert "agent-failure-detail" in caplog.text


class TestRunHeavyDreamPass:
    @pytest.fixture(autouse=True)
    def _database(self) -> None:
        open_writable(get_db_path()).connection.close()

    def test_prepass_resolves_a_task_that_git_shows_done(self, tmp_path: Path) -> None:
        repo = tmp_path / "repo"
        repo.mkdir()
        git = str(shutil.which("git"))
        subprocess.run([git, "-C", str(repo), "init", "-q", "-b", "main"], check=True)
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        subprocess.run([git, "-C", str(repo), *identity, "commit", "--allow-empty", "-qm", "x (#5)"], check=True)
        subprocess.run([git, "-C", str(repo), "remote", "add", "origin", "git@github.com:acme/repo.git"], check=True)
        db = open_writable(get_db_path())
        opened = "Opened https://github.com/acme/repo/pull/5."
        task = {"name": "task/t", "entityType": "task", "observations": [opened], "status": "planned"}
        db.entities.create("proj", [task])
        db.projects.add_path("proj", str(repo))
        db.connection.close()

        assert "[proj/task/t] - resolved: PR #5 merged on main (auto)" in dream._dream_prepass()

    def test_returns_audit_summary_end_to_end(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(dream.shutil, "which", lambda _: "/usr/bin/claude")
        monkeypatch.setattr(dream, "get_dream_heavy_model", lambda: _MODEL)

        captured: dict[str, object] = {}

        async def fake_spawn(
            command: list[str],
            *,
            env: dict[str, str] | None = None,
            timeout: float = 0,
            transcript: list[str] | None = None,
        ) -> str:
            captured["command"] = command
            return _dream_payload("[mcp-memory/task/old] - merged into task/new")

        monkeypatch.setattr(dream, "_spawn_agent", fake_spawn)
        result = asyncio.run(dream.run_heavy_dream_pass())
        assert result == "[mcp-memory/task/old] - merged into task/new"
        command = captured["command"]
        assert isinstance(command, list)
        assert "mcp__memory__merge_entities" not in command
        assert "mcp__memory__vote" not in command

    def test_backs_up_the_database_before_the_pass(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(dream.shutil, "which", lambda _: "/usr/bin/claude")

        async def fake_spawn(
            command: list[str],
            *,
            env: dict[str, str] | None = None,
            timeout: float = 0,
            transcript: list[str] | None = None,
        ) -> str:
            assert len(list((get_db_path().parent / "backups").glob("memory-*.db"))) == 1
            return _dream_payload("[p/task/x] - merged")

        monkeypatch.setattr(dream, "_spawn_agent", fake_spawn)
        monkeypatch.setattr(dream, "get_dream_heavy_model", lambda: _MODEL)
        asyncio.run(dream.run_heavy_dream_pass())

    def test_skips_the_backup_when_backups_are_disabled(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(dream.shutil, "which", lambda _: None)
        monkeypatch.setenv("MCP_MEMORY_BACKUP_ENABLED", "false")
        asyncio.run(dream.run_heavy_dream_pass())
        assert not (get_db_path().parent / "backups").exists()

    def test_aborts_the_pass_when_the_backup_fails(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(dream.shutil, "which", lambda _: "/usr/bin/claude")

        def fail() -> None:
            raise OSError("disk full")

        async def must_not_spawn(*_: object, **__: object) -> str:
            raise AssertionError("spawned without a backup")

        monkeypatch.setattr(dream.backup, "backup_database", fail)
        monkeypatch.setattr(dream, "_spawn_agent", must_not_spawn)
        assert asyncio.run(dream.run_heavy_dream_pass()).startswith("dream ")

    def test_reports_missing_claude_cli(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(dream.shutil, "which", lambda _: None)
        result = asyncio.run(dream.run_heavy_dream_pass())
        assert "claude CLI not found" in result

    def test_rejects_unexpected_model(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(dream.shutil, "which", lambda _: "/usr/bin/claude")
        monkeypatch.setattr(dream, "get_dream_heavy_model", lambda: _MODEL)

        async def fake_spawn(
            command: list[str],
            *,
            env: dict[str, str] | None = None,
            timeout: float = 0,
            transcript: list[str] | None = None,
        ) -> str:
            return _dream_payload("[p/task/x] - merged", model="global.anthropic.claude-opus-4-8-v1:0")

        monkeypatch.setattr(dream, "_spawn_agent", fake_spawn)
        result = asyncio.run(dream.run_heavy_dream_pass())
        assert "unexpected model" in result


class TestHeavyDreamPrepass:
    @pytest.fixture(autouse=True)
    def _fake_claude(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(dream.shutil, "which", lambda _: "/usr/bin/claude")
        monkeypatch.setattr(dream, "get_dream_heavy_model", lambda: _MODEL)
        db = open_writable(get_db_path())
        db.entities.create("proj", [{"name": "task/dup", "entityType": "task", "observations": ["o"]}])
        db.entities.create("proj", [{"name": "dup", "entityType": "task", "observations": ["p"]}])
        db.connection.close()

    def test_applies_safe_steps_before_the_audit_and_lists_them_first(self, monkeypatch: pytest.MonkeyPatch) -> None:
        prompts: list[str] = []

        async def fake_spawn(command: list[str], **_: object) -> str:
            prompts.append(command[command.index("-p") + 1])
            return _dream_payload("[proj/task/x] - deleted: wrong")

        monkeypatch.setattr(dream, "_spawn_agent", fake_spawn)
        result = asyncio.run(dream.run_heavy_dream_pass())

        lines = result.splitlines()
        assert lines[0].startswith("[proj/dup] - merged into task/dup")
        assert lines[-1] == "[proj/task/x] - deleted: wrong"
        assert '"name":"dup"' not in prompts[0]

    def test_prepass_failure_aborts_without_spawning(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def fail(*_: object) -> list[str]:
            raise OSError("locked")

        async def must_not_spawn(*_: object, **__: object) -> str:
            raise AssertionError("spawned after a failed prepass")

        monkeypatch.setattr(dream, "_dream_prepass", fail)
        monkeypatch.setattr(dream, "_spawn_agent", must_not_spawn)
        assert asyncio.run(dream.run_heavy_dream_pass()) == "dream prepass failed"

    def test_prepass_lines_follow_a_failed_agent_message(self, monkeypatch: pytest.MonkeyPatch) -> None:
        async def fake_spawn(*_: object, **__: object) -> str:
            raise RuntimeError("dream agent exited with an error")

        monkeypatch.setattr(dream, "_spawn_agent", fake_spawn)
        result = asyncio.run(dream.run_heavy_dream_pass())

        assert result.startswith("dream ")
        assert "merged into task/dup" in result
        assert not dream._pass_succeeded(result)

    def test_unexpected_error_keeps_prepass_lines_and_fails_cleanly(
        self, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
    ) -> None:
        def explode(*_: object, **__: object) -> str:
            raise KeyError("tool")

        monkeypatch.setattr(dream, "_heavy_dream_audit", explode)
        result = asyncio.run(dream.run_heavy_dream_pass())

        assert result.startswith("dream failed: KeyError")
        assert "merged into task/dup" in result
        assert "KeyError" in caplog.text


class TestHeavyDreamAudit:
    def test_trim_step_carries_must_keep_hashes(self) -> None:
        db = open_writable(get_db_path())
        db.entities.create("proj", [{"name": "project/proj", "entityType": "project", "observations": ["root"]}])
        words = ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel", "india", "juliet", "kilo"]
        db.entities.create(
            "proj",
            [{"name": "task/big", "entityType": "task", "observations": [f"{w} distinct fact" for w in words * 3]}],
        )
        db.entities.set_status("proj", "task/big", "resolved")
        db.connection.close()

        steps = json.loads(dream._heavy_dream_audit(30))["steps"]
        trims = [step for step in steps if step["tool"] == "trim_observations_to_outcome"]

        assert trims
        for step in trims:
            assert "keep_hashes" not in step["arguments"]
            assert step["arguments"]["must_keep_hashes"]
            assert step["needs_review"] is True

    def test_capped_audit_spans_projects(self) -> None:
        db = open_writable(get_db_path())
        for index in range(8):
            db.entities.create("alpha", [{"name": f"task/a{index}", "entityType": "task", "observations": ["o"]}])
        db.entities.create("beta", [{"name": "task/b0", "entityType": "task", "observations": ["o"]}])
        db.connection.close()

        audit = json.loads(dream._heavy_dream_audit(3))

        assert {orphan["project"] for orphan in audit["report"]["orphans"]} == {"alpha", "beta"}

    def test_audit_is_trimmed_to_the_byte_budget(self, monkeypatch: pytest.MonkeyPatch) -> None:
        db = open_writable(get_db_path())
        for index in range(30):
            db.entities.create("alpha", [{"name": f"task/a{index}", "entityType": "task", "observations": ["o"]}])
        db.connection.close()
        monkeypatch.setattr(dream, "_HEAVY_DREAM_AUDIT_MAX_BYTES", 1500)

        audit = dream._heavy_dream_audit(30)

        assert 0 < len(audit.encode()) <= 1500


def _pi_message(text: str, *, stop_reason: str = "stop", cost: float = 0.01) -> str:
    message = {
        "role": "assistant",
        "model": "m",
        "stopReason": stop_reason,
        "content": [{"type": "text", "text": text}],
        "usage": {"input": 5, "output": 7, "cacheRead": 100, "cacheWrite": 20, "cost": {"total": cost}},
    }
    return json.dumps({"type": "message_end", "message": message})


class TestPiBackend:
    @pytest.fixture
    def pi_dirs(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
        agent_dir, user_dir = tmp_path / "dream-agent", tmp_path / "pi"
        user_dir.mkdir()
        monkeypatch.setattr(dream, "get_dream_agent_dir", lambda: agent_dir)
        monkeypatch.setattr(dream, "get_pi_agent_dir", lambda: user_dir)
        return agent_dir, user_dir

    def test_prefers_pi_over_claude_and_returns_summed_telemetry(
        self, monkeypatch: pytest.MonkeyPatch, pi_dirs: tuple[Path, Path]
    ) -> None:
        _, user_dir = pi_dirs
        (user_dir / "settings.json").write_text(json.dumps({"defaultProvider": "prov", "defaultModel": "m1"}))
        monkeypatch.setattr(dream, "_pi_bin", lambda: "/usr/bin/pi")
        monkeypatch.setattr(dream, "_claude_bin", lambda: "/usr/bin/claude")
        captured: dict[str, object] = {}

        async def fake_spawn(
            command: list[str],
            *,
            env: dict[str, str] | None = None,
            timeout: float = 0,
            transcript: list[str] | None = None,
        ) -> str:
            captured["command"], captured["env"] = command, env
            lines = [_pi_message("working", cost=0.01), _pi_message("[p/e] - demoted", cost=0.02)]
            assert transcript is not None
            transcript.extend(f"{line}\n" for line in lines)
            return "\n".join(lines)

        monkeypatch.setattr(dream, "_spawn_agent", fake_spawn)
        assert asyncio.run(dream.run_dream_pass()) == "[p/e] - demoted"
        command, env = cast("list[str]", captured["command"]), cast("dict[str, str]", captured["env"])
        assert command[0] == "/usr/bin/pi"
        assert command[command.index("--model") + 1] == "prov/m1"
        assert env["PI_CODING_AGENT_DIR"] == str(pi_dirs[0])
        metrics = dream._pass_metrics
        assert metrics is not None
        assert (metrics["num_turns"], metrics["input_tokens"], metrics["output_tokens"]) == (2, 10, 14)
        assert (metrics["cache_read_tokens"], metrics["cache_creation_tokens"]) == (200, 40)
        assert metrics["cost_usd"] == pytest.approx(0.03)
        (saved,) = (get_db_path().parent / "backups").glob("dream-light-*.jsonl")
        assert "working" in saved.read_text()

    def test_falls_back_to_claude_when_no_pi_model_resolves(
        self, monkeypatch: pytest.MonkeyPatch, pi_dirs: tuple[Path, Path]
    ) -> None:
        monkeypatch.setattr(dream, "_pi_bin", lambda: "/usr/bin/pi")
        monkeypatch.setattr(dream, "_claude_bin", lambda: "/usr/bin/claude")
        monkeypatch.setattr(dream, "get_dream_model", lambda: _MODEL)
        commands: list[list[str]] = []

        async def fake_spawn(
            command: list[str],
            *,
            env: dict[str, str] | None = None,
            timeout: float = 0,
            transcript: list[str] | None = None,
        ) -> str:
            commands.append(command)
            return _dream_payload("[p/e] - demoted")

        monkeypatch.setattr(dream, "_spawn_agent", fake_spawn)
        assert asyncio.run(dream.run_dream_pass()) == "[p/e] - demoted"
        assert commands[0][0] == "/usr/bin/claude"

    def _fake_pi_and_claude(
        self, settings: Callable[..., None], monkeypatch: pytest.MonkeyPatch, tmp_path: Path, pi_stderr: str
    ) -> None:
        settings(dream_pi_model_light="ext/m1")
        pi_bin, claude_bin, payload = tmp_path / "pi-cli", tmp_path / "claude", tmp_path / "payload.jsonl"
        pi_bin.write_text(f"#!/bin/sh\necho '{pi_stderr}' >&2\nexit 1\n")
        payload.write_text(_dream_payload("[p/e] - demoted"))
        claude_bin.write_text(f"#!/bin/sh\ncat {payload}\n")
        for fake_bin in (pi_bin, claude_bin):
            fake_bin.chmod(0o755)
        monkeypatch.setattr(dream, "_pi_bin", lambda: str(pi_bin))
        monkeypatch.setattr(dream, "_claude_bin", lambda: str(claude_bin))
        monkeypatch.setattr(dream, "get_dream_model", lambda: _MODEL)

    def test_falls_back_to_claude_when_pi_cannot_find_the_model(
        self,
        settings: Callable[..., None],
        monkeypatch: pytest.MonkeyPatch,
        pi_dirs: tuple[Path, Path],
        tmp_path: Path,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        self._fake_pi_and_claude(
            settings,
            monkeypatch,
            tmp_path,
            'Error: Model "ext/m1" not found. Use --list-models to see available models.',
        )
        with caplog.at_level("WARNING", logger="mcp-memory"):
            assert asyncio.run(dream.run_dream_pass()) == "[p/e] - demoted"
        assert "dream_pi_extensions" in caplog.text

    def test_a_pi_custom_model_warning_does_not_fall_back_to_claude(
        self,
        settings: Callable[..., None],
        monkeypatch: pytest.MonkeyPatch,
        pi_dirs: tuple[Path, Path],
        tmp_path: Path,
    ) -> None:
        self._fake_pi_and_claude(
            settings,
            monkeypatch,
            tmp_path,
            'Warning: Model "ext/m1" not found for provider "ext". Using custom model id.',
        )
        assert asyncio.run(dream.run_dream_pass()) == "dream agent exited with an error"

    def test_model_comes_from_env_then_agent_settings_then_user_default(
        self, settings: Callable[..., None], monkeypatch: pytest.MonkeyPatch, pi_dirs: tuple[Path, Path]
    ) -> None:
        agent_dir, user_dir = pi_dirs
        agent_dir.mkdir()
        (user_dir / "settings.json").write_text(json.dumps({"defaultModel": "user-default"}))
        resolve = lambda heavy: dream._resolve_pi_model(heavy=heavy, agent_dir=agent_dir, user_dir=user_dir)  # ruff: ignore[lambda-assignment]
        assert resolve(False) == "user-default"
        (agent_dir / "settings.json").write_text(json.dumps({"dreamModelLight": "from-settings"}))
        assert resolve(False) == "from-settings"
        assert resolve(True) == "user-default"
        settings(dream_pi_model_light="from-env")
        assert resolve(False) == "from-env"

    def test_command_loads_only_memory_tools_and_denies_mutations(self) -> None:
        light = dream.PassSpec(heavy=False, limit=7, timeout=1)
        command = dream.build_pi_command(
            pi_bin="pi", model="p/m", prompt="go", disallowed=light.disallowed, extensions=("/ext.ts",), rules="r"
        )
        assert command[-1] == "go"
        assert command[command.index("--tools") + 1] == "mcp__memory__*"
        assert command[command.index("--append-system-prompt") + 1] == "r"
        assert command[command.index("-e") : command.index("-e") + 4] == ["-e", "/ext.ts", "-e", "builtin:mcp"]
        excluded = command[command.index("--exclude-tools") + 1].split(",")
        assert "mcp__memory__merge_entities" in excluded
        assert "mcp__memory__vote" not in excluded
        assert "Bash" not in excluded

    def test_unparsable_agent_mcp_config_stops_setup_and_stays_unchanged(self, tmp_path: Path) -> None:
        agent_dir = tmp_path / "dream-agent"
        agent_dir.mkdir()
        (agent_dir / "mcp.json").write_text('{"mcpServers": {')

        with pytest.raises(json.JSONDecodeError):
            dream._prepare_pi_agent_dir(agent_dir, tmp_path / "pi", "http://h/mcp")

        assert (agent_dir / "mcp.json").read_text() == '{"mcpServers": {'

    def test_agent_dir_is_created_linked_and_keeps_user_edits(self, tmp_path: Path) -> None:
        agent_dir, user_dir = tmp_path / "dream-agent", tmp_path / "pi"
        user_dir.mkdir()
        (user_dir / "auth.json").write_text("{}")
        dream._prepare_pi_agent_dir(agent_dir, user_dir, "http://h/mcp")
        assert json.loads((agent_dir / "mcp.json").read_text())["mcpServers"]["memory"]["exposure"] == "direct"
        assert (agent_dir / "auth.json").resolve() == (user_dir / "auth.json").resolve()
        assert not (agent_dir / "models.json").exists()
        moved = tmp_path / "moved"
        moved.mkdir()
        (moved / "auth.json").write_text("{}")
        dream._prepare_pi_agent_dir(agent_dir, moved, "http://h/mcp")
        assert (agent_dir / "auth.json").resolve() == (moved / "auth.json").resolve()
        (agent_dir / "settings.json").write_text('{"dreamModelHeavy": "mine"}')
        (agent_dir / "mcp.json").write_text(
            '{"mcpServers": {"memory": {"type": "stdio", "command": "x", "timeout": 5, "headers": {"X-Mine": "1"}},'
            ' "other": {"command": "y"}}}'
        )
        dream._prepare_pi_agent_dir(agent_dir, user_dir, "http://h/mcp")
        assert json.loads((agent_dir / "settings.json").read_text()) == {"dreamModelHeavy": "mine"}
        servers = json.loads((agent_dir / "mcp.json").read_text())["mcpServers"]
        assert servers == {
            "memory": {
                "type": "http",
                "url": "http://h/mcp",
                "exposure": "direct",
                "timeout": 5,
                "headers": {"X-Mine": "1", dream.DREAM_CALLER_HEADER: "1"},
            }
        }

    def test_error_stop_reason_fails_the_pass(self) -> None:
        stdout = "\n".join([_pi_message("x"), _pi_message("", stop_reason="error")])
        with pytest.raises(RuntimeError, match="reported an error"):
            dream.parse_pi_result(stdout, duration_ms=1)

    def test_a_truncated_last_message_fails_the_pass(self) -> None:
        with pytest.raises(RuntimeError, match="reported an error"):
            dream.parse_pi_result(_pi_message("cut off", stop_reason="length"), duration_ms=1)

    def test_completed_compaction_usage_is_added_to_the_totals(self) -> None:
        compaction = {"type": "compaction_end", "result": {"usage": {"input": 1, "cost": {"total": 0.5}}}}
        aborted = {"type": "compaction_end", "aborted": True}
        stdout = "\n".join([_pi_message("ok", cost=0.25), json.dumps(compaction), json.dumps(aborted)])
        result = dream.parse_pi_result(stdout, duration_ms=1)
        assert (result["num_turns"], result["input_tokens"]) == (1, 6)
        assert result["cost_usd"] == pytest.approx(0.75)

    def test_an_error_that_pi_retried_past_is_not_a_failure(self) -> None:
        stdout = "\n".join([_pi_message("", stop_reason="error"), _pi_message("[p/e] - demoted")])
        assert dream.parse_pi_result(stdout, duration_ms=1)["text"] == "[p/e] - demoted"

    def test_memory_tool_calls_are_recorded_from_pi_events(self) -> None:
        dream_status.clear()
        dream_status.record_pass_start("light")
        event = {"type": "tool_execution_start", "toolName": "mcp__memory__vote", "args": {"project": "p", "name": "e"}}
        TestSpawnProgress._spawn([json.dumps(event)])
        status = dream_status.read_status()
        assert status is not None
        assert status["progress"]["calls"] == ["vote p e"]


class TestDistillPass:
    @pytest.fixture(autouse=True)
    def _claude(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(dream.shutil, "which", lambda _: "/usr/bin/claude")
        monkeypatch.setattr(dream, "get_dream_model", lambda: _MODEL)
        db = open_writable(get_db_path())
        db.capture.enqueue("proj", "why use sqlite?", "Because the server owns one file.")
        db.connection.close()

    @staticmethod
    def _queued() -> int:
        db = open_writable(get_db_path())
        try:
            return len(db.capture.pending(10))
        finally:
            db.connection.close()

    def _spawn(self, monkeypatch: pytest.MonkeyPatch, text: str, captured: dict[str, object]) -> None:
        async def fake_spawn(command: list[str], **_: object) -> str:
            captured["command"] = command
            return _dream_payload(text)

        monkeypatch.setattr(dream, "_spawn_agent", fake_spawn)

    def test_gives_the_queued_turns_to_the_agent_then_clears_them(self, monkeypatch: pytest.MonkeyPatch) -> None:
        captured: dict[str, object] = {}
        self._spawn(monkeypatch, "[proj/task/t] - added", captured)

        assert asyncio.run(dream.run_distill_pass()) == "[proj/task/t] - added"
        assert "Because the server owns one file." in " ".join(captured["command"])  # type: ignore[arg-type]
        assert "mcp__memory__add_observations" not in " ".join(captured["command"])  # type: ignore[arg-type]
        assert self._queued() == 0

    def test_keeps_the_queue_when_the_pass_fails(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(dream.shutil, "which", lambda _: None)

        assert asyncio.run(dream.run_distill_pass()).startswith("dream ")
        assert self._queued() == 1

    def test_does_nothing_when_the_queue_is_empty(self, monkeypatch: pytest.MonkeyPatch) -> None:
        db = open_writable(get_db_path())
        db.capture.purge([row.id for row in db.capture.pending(10)])
        db.connection.close()
        captured: dict[str, object] = {}
        self._spawn(monkeypatch, "x", captured)

        assert asyncio.run(dream.run_distill_pass()) == "nothing queued"
        assert "command" not in captured
