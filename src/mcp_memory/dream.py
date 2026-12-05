"""Opt-in idle-time dream curation of the memory graph, run inside the mcp-memory server.

While the server is idle, the scheduler spawns an ephemeral headless ``pi -p`` (or ``claude -p``
when pi is absent or has no model) agent that demotes (light tier) or merges and demotes (heavy tier) stale entities
through the mcp-memory tools. The heavy tier may also soft-delete wrong entities,
observations and relations, all restorable until a grace-window purge.
"""

from __future__ import annotations

import asyncio
from collections import Counter
from dataclasses import dataclass, field
from itertools import zip_longest
import json
import logging
import os
from pathlib import Path
import re
import secrets
import shutil
import sqlite3
import tempfile
import time
from typing import TYPE_CHECKING, TypedDict, cast

from . import activity, backup, dream_status, telemetry
from .atomic_write import write_json_atomic
from .audit import audit_graph, propose_plan
from .config import (
    DREAM_SESSION_ENV,
    get_backup_enabled,
    get_capture_enabled,
    get_config_path,
    get_db_path,
    get_dream_agent_dir,
    get_dream_enabled,
    get_dream_heavy_enabled,
    get_dream_heavy_idle_seconds,
    get_dream_heavy_max_ops,
    get_dream_heavy_model,
    get_dream_heavy_poll_seconds,
    get_dream_heavy_timeout,
    get_dream_idle_seconds,
    get_dream_max_votes,
    get_dream_model,
    get_dream_pi_extensions,
    get_dream_pi_model,
    get_dream_poll_seconds,
    get_dream_timeout,
    get_memory_url,
    get_pi_agent_dir,
)
from .github_issues import IssueStates
from .jsonc import read_config, write_config
from .plan_apply import apply_safe_steps, archive_stale, resolve_done_tasks
from .storage import open_readonly, open_writable
from .storage.operations.maintenance import GC_DOWNVOTE_FLOOR
from .tool_names import MUTATING_TOOLS

__all__ = ["dream_status", "shutil", "time"]

logger = logging.getLogger("mcp-memory")

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from mcp.server.mcpserver import Context

    from .storage.repositories.capture import CapturedTurn


class SpawnResult(TypedDict):
    """The outcome of an isolated agent spawn: findings plus the reported metrics.

    ``ok`` distinguishes a real result from a handled failure (whose message is
    carried in ``text``). Metrics come from the agent's output (the ``claude -p`` result
    event, or the ``pi`` assistant messages) and are None when the spawn failed or the
    output omitted them.
    """

    text: str
    ok: bool
    duration_ms: int | None
    num_turns: int | None
    cost_usd: float | None
    input_tokens: int | None
    output_tokens: int | None
    cache_read_tokens: int | None
    cache_creation_tokens: int | None
    error_type: str | None


# --strict-mcp-config isolates MCP servers but not built-ins. Deny the write/exec
# ones so the agent cannot touch the filesystem or spawn processes, and the
# read/web ones (Read/Grep/Glob/WebFetch/WebSearch) so it is forced onto the
# mcp__memory__* graph tools - otherwise it answers from files on disk and cites
# file paths instead of the [project/entity] slugs the dream audit format requires.
_DISALLOWED_BUILTINS = (
    "Bash",
    "Write",
    "Edit",
    "NotebookEdit",
    "Agent",
    "Read",
    "Grep",
    "Glob",
    "WebFetch",
    "WebSearch",
)

# Deny rules override the inherited permissions.allow wildcard; an allow-list cannot.
# The dream curation pass may vote entities and observations (its only mutation),
# so vote is the memory tool it is NOT denied; every other mutation and every
# built-in stays denied, keeping grooming to demote-never-delete.
_LIGHT_TIER_ALLOWED = {"vote"}
DREAM_DISALLOWED_TOOLS: tuple[str, ...] = (
    *(f"mcp__memory__{tool}" for tool in MUTATING_TOOLS if tool not in _LIGHT_TIER_ALLOWED),
    *_DISALLOWED_BUILTINS,
)

# The heavy tier is allowed only lossless or reversible tools: vote, merges, rename_entity,
# create_relations, the soft-deleting delete_* and trim tools, and restores. create_entities and
# add_observations exist only for splits. Edit, status, project, metadata and move tools stay denied.
_HEAVY_TIER_ALLOWED = {
    "vote",
    "merge_entities",
    "merge_observations",
    "rename_entity",
    "create_relations",
    "create_entities",
    "add_observations",
    "delete_entity",
    "delete_observations",
    "delete_relation",
    "trim_observations_to_outcome",
    "restore_entity",
    "restore_observations",
    "restore_relation",
}
HEAVY_DREAM_DISALLOWED_TOOLS: tuple[str, ...] = (
    *(f"mcp__memory__{tool}" for tool in MUTATING_TOOLS if tool not in _HEAVY_TIER_ALLOWED),
    *_DISALLOWED_BUILTINS,
)

# The distill tier may only add observations, so a queued conversation never changes the graph otherwise.
_DISTILL_TIER_ALLOWED = {"add_observations"}
DISTILL_DISALLOWED_TOOLS: tuple[str, ...] = (
    *(f"mcp__memory__{tool}" for tool in MUTATING_TOOLS if tool not in _DISTILL_TIER_ALLOWED),
    *_DISALLOWED_BUILTINS,
)
_DISTILL_MAX_TURNS = 20

# Request header marking calls from a spawned dream agent, so the server can apply dream-only guards.
DREAM_CALLER_HEADER = "x-mcp-memory-dream"

# Startup wait for the spawned agent's mcp-memory HTTP connection (ms). Without
# it, claude begins its first turn mid-handshake and the model reports the graph
# unreachable.
_MCP_STARTUP_TIMEOUT_MS = "30000"
# The CLI defers MCP tools behind a ToolSearch discovery step by default. A small
# dream model then wastes turns "loading schemas" and can wrongly report the
# graph empty, so force every mcp__memory__* tool to load upfront. CLI-internal
# env var (no public flag); an unrecognised value is ignored, reverting to default.
_ENABLE_TOOL_SEARCH = "false"

# The spawned agent runs against an isolated CLAUDE_CONFIG_DIR so it never reads
# the user's ~/.claude hooks or SessionStart skills - those inject reminders that
# derail the small dream model into thinking the graph is unreachable. These
# minimal settings pre-approve the memory tools (the deny-list still subtracts the
# mutating ones) with no hooks of any kind.
AGENT_SETTINGS: dict[str, object] = {"permissions": {"allow": ["mcp__memory__*"]}}

# ``--bare`` skips CLAUDE.md and every built-in extra, so the dream rules are appended to the
# system prompt from the files llm-prompts installs under the Claude config directory.
# Each entry lists a file's paths in order of preference. shortcut: the memory-review path serves installs
# that predate the heavy-dream rename, drop it once llm-prompts reinstalls everywhere.
_RULE_FILES = (
    ("rules/memory.md",),
    ("rules/memory-read.md",),
    ("skills/heavy-dream/SKILL.md", "skills/memory-review/SKILL.md"),
)
_FRONTMATTER = re.compile(r"\A---\n.*?\n---\n", re.DOTALL)
_RULES_PRECEDENCE = (
    "Background memory rules follow. Your task prompt overrides them wherever they conflict. "
    "You have only the mcp__memory__* tools, no shell and no subagents: skip every step that needs anything else."
)
_INTERACTIVE_HEAVY_DREAM_PROMPT = (
    "Run a heavy dream with me: audit and clean up the memory graph by the heavy-dream checklist in your system "
    "prompt. First run `mcp-memory utils audit --all-projects --propose-plan`, then work through the checklist. "
    "You may move entities across scopes, change task status, write outcome summaries with edit_observation or "
    "add_observations, extract patterns into new entities, and check steering files against memory. "
    "Before you change anything that already exists (delete, edit or trim, merge, move, status change, or the "
    "audit's `--apply`), list each change and wait for my yes. This overrides any checklist step. "
    "For each open task with no commit or merged PR as evidence, ask me whether it is done before you change it. "
    "For each review_stale_task step, check the work and offer its suggested status."
)
# A ``--bare`` run reads Anthropic credentials only from ANTHROPIC_API_KEY.
_AUTH_FAILURE = re.compile(r"not logged in|invalid api key", re.IGNORECASE)
_MODEL_NOT_FOUND = re.compile(r'Model "[^"]*" not found\. Use --list-models')

DREAM_RITUAL = (
    "You are a memory curation agent grooming a knowledge graph while it is idle, "
    "with access to the mcp__memory__* tools. "
    "The mcp__memory server may report as 'still connecting' on your very first "
    "turn; ignore that and CALL a memory tool anyway - the connection completes "
    "before the call runs. "
    "Your ONLY permitted mutations are vote with a vote of -1 on an entity, to DEMOTE "
    "entities in ranking, and vote with a vote of -1 on an observation, to DEMOTE a single "
    "stale observation within an entity. You must NEVER delete anything and NEVER cast "
    "a positive vote. Deletion and promotion are not your job. "
    "Search broadly ACROSS ALL PROJECTS (search_all_projects, then search_nodes "
    "and get_entity_with_relations to confirm) for entities "
    "that are stale, superseded, or duplicated by a better entity. Before voting, "
    "inspect each candidate's current vote_score: do NOT downvote an entity that is "
    "already strongly negative (a score at or below {gc_floor}), because the ranking "
    "penalty has already saturated and further votes are wasted. "
    "To demote an individual observation, read the content_hash field off that "
    "observation object in the tool results and pass it to vote "
    "(observationHash=...) - you do NOT need to paste the observation's content. "
    "Never downvote an observation whose from is user. "
    "Demote at most {max_votes} entities or observations this pass - be conservative "
    "and prefer clear noise over borderline calls. "
    "When you vote, pass the entity's exact project and name slug VERBATIM from the "
    "tool results. "
    "Finish with a terse audit summary: exactly one line per demotion. For an entity "
    "use '[project/entity-name] - reason'; for an observation include the word "
    "'observation' in the reason and the entity's content-hash in the slug, e.g. "
    "'[project/entity-name#a1b2c3d4] - observation demoted: stale'. Emit the single "
    "line 'nothing demoted' if you found no clear candidates."
)

DISTILL_RITUAL = (
    "You are a memory distilling agent. Below are finished conversation turns, each a user prompt and the "
    "assistant's reply. Find the durable facts in them: decisions with their why, gotchas, preferences and "
    "where things live. Skip chatter, task progress and anything the code or git history already shows. "
    "Never record secrets, credentials, tokens or personal data. Use the mcp__memory__ search tools to find "
    "the entity in the turn's project that each fact belongs to, and skip a fact memory already holds. "
    "Add each fact with add_observations, in the turn's project, and pass provenance 'inferred'. "
    "Finish with a terse audit summary: exactly one line per fact added, '[project/entity-name] - added: "
    "<the fact in a few words>'. Emit the single line 'nothing added' if no turn holds a durable fact.\n\n"
    "Turns:\n{turns}"
)

_HEAVY_DREAM_PREAMBLE = (
    "You are a memory curation agent doing structural grooming of a knowledge graph "
    "while it is idle, with access to the mcp__memory__* tools. "
    "The mcp__memory server may report as 'still connecting' on your very first "
    "turn; ignore that and CALL a memory tool anyway - the connection completes "
    "before the call runs. "
    "Work through the heavy-dream checklist in your background rules. These headless rules OVERRIDE "
    "the checklist: there are no subagents, no user and no CLI, and the deterministic "
    "audit below is already done. Skip any step that needs a denied tool and never try "
    "to work around a denial. "
    "Your ONLY permitted mutations are the tools not denied to you. Code has already "
    "applied the safe audit steps (renames, merges of an unprefixed entity into its prefixed twin, "
    "feature relinks, redundant label edits, done-task resolves, stale archives) before this pass, and the audit below "
    "was taken after that. "
    "NEVER cast a positive vote. Delete only content that is outright wrong or misleading "
    "and that you read live. Prefer merge_entities, merge_observations or a -1 vote to a delete. "
    "Use rename_entity only for audit rename_entity steps with needs_review false. "
    "Use merge_observations (same entity, by content_hash) to fold duplicate observations. "
    "Do not archive or change status. Code already resolved planned and in-progress tasks that git or a "
    "closed issue shows done, and archived stale resolved entities. Leave review_stale_task steps to an "
    "interactive heavy dream. The checklist's "
    "section 5 'archive or delete resolved tasks' does not apply: never delete a task for being "
    "old or resolved. Never delete an entity that has live depends-on or implements edges. "
    "Use trim_observations_to_outcome only on audit trim steps. Their must_keep_hashes are the "
    "minimum to keep, not a drop list. Read every observation live, and also keep each one that "
    "holds a distinct fact still true now. Observations recording a user correction, decision "
    "or lesson (Correction, User corrected, pushed back, decision, decided, User chose, Lesson, "
    "Resolved:, Outcome:) are never trimmed, and observations whose from is user are never trimmed, "
    "deleted, merged away or demoted: the server keeps them. "
    "Prefer demoting inferred observations that an observed one contradicts. "
    "Demote or delete an observation only if its fact is false or stale now. A later observation "
    "that corrects its framing or scope is not a reason. "
    "Use create_relations only between entities you have read live. Add 'task implements feature' "
    "only when one feature clearly covers the task's change. Skip a task that spans several "
    "features or fits none, and skip star_graph_tasks entries that are not belongs-to. Delete a "
    "relation only to replace a task's belongs-to project edge with the implements edge you just "
    "added, or when the edge is outright wrong. "
    "Use create_entities and add_observations only to split an audit consider_split entity in the "
    "same project. Copy observation text verbatim without provenance, give each new entity a "
    "relation, then delete "
    "the moved observations from the source. Never move one whose from is user. Never write new facts. "
    "Use restore_* only to undo an operation you made in this pass. "
    "Re-read each target live before acting, and pass each entity's exact project and "
    "name slug VERBATIM. "
    "Spread operations across projects. "
    "Do at most {max_ops} operations this pass. Skip any entity already at or below a "
    "vote score of {gc_floor}. "
)

_HEAVY_DREAM_AUDIT_FORMAT = (
    "Finish with a terse audit summary: exactly one line per operation in the form "
    "'[project/entity-name] - action reason' (the affected slug in square brackets, "
    "then a hyphen, then the action and a few words of why, e.g. "
    "'[proj/task/old] - merged into task/new: duplicate'). Other actions: "
    "'renamed to <new>', 'linked <type> -> <target>', 'unlinked <type> -> <target>', "
    "'deleted: <why>', 'trimmed: <why>', 'created from split of <source>', 'restored: <why>'. For an "
    "observation-level operation, include the word 'observation' in the reason and the "
    "entity's content-hash in the slug, e.g. '[proj/task/a#a1b2c3d4] - observation "
    "demoted: stale' or '[proj/task/a#a1b2c3d4] - merged observation into #deadbeef: "
    "duplicate' or '[proj/task/a#a1b2c3d4] - observation deleted: wrong'. "
    "Emit the single line 'nothing changed' if you changed nothing. "
    "Emit only these lines: no counts, totals, headings or prose. This overrides the checklist's "
    "final report step."
)

_HEAVY_DREAM_AUDIT_MAX_BYTES = 200_000


def _project_of(item: object) -> object:
    """Return the project an audit finding or plan step belongs to."""
    if isinstance(item, dict):
        arguments = item.get("arguments")
        return item.get("project") or (arguments.get("project") if isinstance(arguments, dict) else None)
    return item


def _round_robin_by_project[T](items: list[T]) -> list[T]:
    """Interleave items one per project in turn, keeping each project's own order."""
    groups: dict[object, list[T]] = {}
    for item in items:
        groups.setdefault(_project_of(item), []).append(item)
    return [item for batch in zip_longest(*groups.values()) for item in batch if item is not None]


def _as_review_step(step: dict[str, object]) -> dict[str, object]:
    """Turn a trim step's keep_hashes into must_keep_hashes, leaving other steps alone."""
    if step.get("tool") != "trim_observations_to_outcome":
        return step
    arguments = {**cast("dict[str, object]", step["arguments"])}
    arguments["must_keep_hashes"] = arguments.pop("keep_hashes")
    return {**step, "arguments": arguments}


def _heavy_dream_audit(max_ops: int, issues: IssueStates | None = None) -> str:
    """Return the compact JSON audit report and proposed plan, each list capped at max_ops across projects."""
    db = open_readonly(get_db_path())
    try:
        report = audit_graph(db, None)
        steps = propose_plan(db, report, issues)
    finally:
        db.connection.close()
    fair_report = {
        key: _round_robin_by_project(value) if isinstance(value, list) else value for key, value in report.items()
    }
    fair_steps = _round_robin_by_project([_as_review_step(step) for step in steps])
    while True:
        capped = {key: value[:max_ops] if isinstance(value, list) else value for key, value in fair_report.items()}
        audit = json.dumps({"report": capped, "steps": fair_steps[:max_ops]}, separators=(",", ":"))
        if len(audit.encode()) <= _HEAVY_DREAM_AUDIT_MAX_BYTES or max_ops <= 1:
            return audit
        max_ops = max_ops * 3 // 4


def _dream_prepass(issues: IssueStates | None = None) -> list[str]:
    """Apply the safe audit steps, resolve done tasks and archive stale entities in code, one audit line per change."""
    db = open_writable(get_db_path())
    try:
        steps = propose_plan(db, audit_graph(db, None), issues)
        lines = [*apply_safe_steps(db, steps), *resolve_done_tasks(db, None, issues), *archive_stale(db)]
    finally:
        db.connection.close()
    return [line for block in lines for line in block.splitlines()]


def _heavy_dream_prompt(max_ops: int, audit: str) -> str:
    """Assemble the heavy dream prompt: preamble, audit, audit-line format."""
    preamble = _HEAVY_DREAM_PREAMBLE.format(max_ops=max_ops, gc_floor=GC_DOWNVOTE_FLOOR)
    return "\n\n".join([preamble, f"Deterministic audit (JSON):\n{audit}", _HEAVY_DREAM_AUDIT_FORMAT])


def _claude_bin() -> str | None:
    """Return the path to the claude CLI, or None if it is not on PATH."""
    return shutil.which("claude")


def _pi_bin() -> str | None:
    """Return the path to the pi CLI, or None if it is not on PATH."""
    return shutil.which("pi")


_PI_MODEL_SETTING = {False: "dreamModelLight", True: "dreamModelHeavy"}
_PI_LINKED_FILES = ("auth.json", "models.json")
_STDIO_KEYS = frozenset({"command", "args", "env", "cwd"})


def load_dream_rules(home: Path | None = None) -> str:
    """Return the installed memory rules and heavy-dream skill under ``home``, skipping any that are missing.

    ``home`` defaults to the Claude config directory.
    """
    home = home or _claude_home()
    texts = [text for paths in _RULE_FILES if (text := _read_first_rule(home, paths))]
    return "\n\n".join([_RULES_PRECEDENCE, *texts]) if texts else ""


def interactive_heavy_dream_command() -> list[str] | None:
    """Return the command for an interactive pi, else claude, session that runs a heavy dream with the user.

    The heavy-dream checklist is appended to the system prompt. Returns None when neither agent is installed.
    """
    if pi_bin := _pi_bin():
        binary, home = pi_bin, get_pi_agent_dir()
    elif claude_bin := _claude_bin():
        binary, home = claude_bin, _claude_home()
    else:
        return None
    checklist = _read_first_rule(home, _RULE_FILES[-1])
    return [binary, *(["--append-system-prompt", checklist] if checklist else []), _INTERACTIVE_HEAVY_DREAM_PROMPT]


def _claude_home() -> Path:
    """Return the Claude config directory."""
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def _read_first_rule(home: Path, paths: tuple[str, ...]) -> str:
    """Return the text of the first installed rule file of ``paths`` under ``home``, or an empty string."""
    return next(filter(None, (_read_rule(home / path) for path in paths)), "")


def _read_rule(path: Path) -> str:
    """Return a rule file's text without its frontmatter, or an empty string if it is missing or unreadable."""
    if not path.is_file():
        return ""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        logger.warning("dream rule unreadable, skipping: %s", path)
        return ""
    return _FRONTMATTER.sub("", text, count=1).strip()


def _read_json_object(path: Path) -> dict[str, object]:
    """Return the JSON object in ``path``, or an empty dict if the file is missing or not a JSON object."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        logger.warning("dream agent file unreadable, ignoring: %s", path)
        return {}
    return data if isinstance(data, dict) else {}


def _prepare_pi_agent_dir(agent_dir: Path, user_dir: Path, memory_url: str) -> None:
    """Create or repair the persistent pi dream agent directory, keeping the user's edits.

    ``settings.json`` is only created when absent. ``mcp.json`` always lists only the memory
    server, as ``http`` with its ``url``, ``direct`` exposure and the dream caller header (its other
    settings, minus any stdio command, are kept), and its other top-level keys are kept. An
    ``mcp.json`` that fails to parse raises and stays unchanged.
    ``auth.json`` and ``models.json`` link to the user's pi directory when that holds them, unless
    the agent directory has its own file.
    """
    agent_dir.mkdir(parents=True, exist_ok=True)
    if not (agent_dir / "settings.json").exists():
        write_json_atomic(agent_dir / "settings.json", {})
    mcp_path = agent_dir / "mcp.json"
    config = read_config(mcp_path)
    servers = config.get("mcpServers")
    current = servers.get("memory") if isinstance(servers, dict) else None
    kept = {k: v for k, v in current.items() if k not in _STDIO_KEYS} if isinstance(current, dict) else {}
    kept_headers = kept.get("headers")
    headers = {**(kept_headers if isinstance(kept_headers, dict) else {}), DREAM_CALLER_HEADER: "1"}
    wanted = {**kept, "type": "http", "url": memory_url, "exposure": "direct", "headers": headers}
    if config.get("mcpServers") != {"memory": wanted}:
        write_config(mcp_path, {**config, "mcpServers": {"memory": wanted}})
    for name in _PI_LINKED_FILES:
        link, target = agent_dir / name, user_dir / name
        if target.exists() and (link.is_symlink() or not link.exists()) and link.resolve() != target.resolve():
            link.unlink(missing_ok=True)
            link.symlink_to(target)


def _resolve_pi_model(*, heavy: bool, agent_dir: Path, user_dir: Path) -> str | None:
    """Return the pi model for a tier: the environment, then the dream agent settings, then the user's pi default."""
    from_env = get_dream_pi_model(heavy=heavy)
    if from_env:
        return from_env
    from_settings = _read_json_object(agent_dir / "settings.json").get(_PI_MODEL_SETTING[heavy])
    if isinstance(from_settings, str) and from_settings:
        return from_settings
    user = _read_json_object(user_dir / "settings.json")
    model, provider = user.get("defaultModel"), user.get("defaultProvider")
    if not isinstance(model, str) or not model:
        return None
    if isinstance(provider, str) and provider and not model.startswith(f"{provider}/"):
        return f"{provider}/{model}"
    return model


def build_pi_command(
    *,
    pi_bin: str,
    model: str,
    prompt: str,
    disallowed: tuple[str, ...],
    extensions: tuple[str, ...],
    rules: str,
) -> list[str]:
    """Build the headless ``pi -p`` argv for a dream spawn that sees only the memory MCP tools."""
    memory_tools = f"{_MEMORY_TOOL_PREFIX}*"
    return [
        pi_bin,
        "-p",
        "--mode",
        "json",
        "--no-session",
        "--model",
        model,
        "--no-extensions",
        *(arg for path in extensions for arg in ("-e", path)),
        "-e",
        "builtin:mcp",
        "--no-skills",
        "--no-context-files",
        "--no-prompt-templates",
        "--no-themes",
        "--no-approve",
        "--tools",
        memory_tools,
        "--exclude-tools",
        ",".join(tool for tool in disallowed if tool.startswith(_MEMORY_TOOL_PREFIX)),
        *(["--append-system-prompt", rules] if rules else []),
        prompt,
    ]


def build_mcp_config(memory_url: str) -> dict[str, object]:
    """Build the --mcp-config payload pointing the spawned agent at mcp-memory only."""
    return {"mcpServers": {"memory": {"type": "http", "url": memory_url, "headers": {DREAM_CALLER_HEADER: "1"}}}}


def is_dream_request(ctx: Context | None) -> bool:
    """Return whether a tool call arrived from a spawned dream agent."""
    headers = None if ctx is None else ctx.headers
    return headers is not None and headers.get(DREAM_CALLER_HEADER) == "1"


def _build_curation_command(
    *,
    claude_bin: str,
    model: str,
    mcp_config_path: str,
    prompt: str,
    disallowed: tuple[str, ...],
    rules: str,
    bare: bool,
) -> list[str]:
    """Build the headless ``claude -p`` argv shared by both dream curation tiers.

    Every spawn drops the built-in tools. ``bare`` also drops the built-in skills, plugins and
    CLAUDE.md, and so needs the memory permissions passed as ``--settings``.
    """
    return [
        claude_bin,
        "-p",
        prompt,
        "--model",
        model,
        "--tools",
        "",
        *(["--bare", "--settings", json.dumps(AGENT_SETTINGS)] if bare else []),
        *(["--append-system-prompt", rules] if rules else []),
        "--mcp-config",
        mcp_config_path,
        "--strict-mcp-config",
        "--disallowedTools",
        *disallowed,
        "--output-format",
        "stream-json",
        "--verbose",
    ]


def build_dream_command(
    *,
    claude_bin: str,
    model: str,
    mcp_config_path: str,
    max_votes: int,
    rules: str = "",
    bare: bool = True,
) -> list[str]:
    """Build the headless ``claude -p`` argv for a downvote-only dream curation spawn."""
    return _build_curation_command(
        claude_bin=claude_bin,
        model=model,
        mcp_config_path=mcp_config_path,
        prompt=DREAM_RITUAL.format(max_votes=max_votes, gc_floor=GC_DOWNVOTE_FLOOR),
        disallowed=DREAM_DISALLOWED_TOOLS,
        rules=rules,
        bare=bare,
    )


def build_heavy_dream_command(
    *,
    claude_bin: str,
    model: str,
    mcp_config_path: str,
    max_ops: int,
    audit: str,
    rules: str = "",
    bare: bool = True,
) -> list[str]:
    """Build the headless ``claude -p`` argv for a structural-review heavy curation spawn."""
    return _build_curation_command(
        claude_bin=claude_bin,
        model=model,
        mcp_config_path=mcp_config_path,
        prompt=_heavy_dream_prompt(max_ops, audit),
        disallowed=HEAVY_DREAM_DISALLOWED_TOOLS,
        rules=rules,
        bare=bare,
    )


def build_spawn_env(config_dir: str, *, base_env: dict[str, str] | None = None) -> dict[str, str]:
    """Return the subprocess env for a dream spawn.

    Inherits the parent environment so AWS/Bedrock credentials still resolve, and
    overrides three keys: CLAUDE_CONFIG_DIR isolates the spawn from the user's
    hooks; MCP_TIMEOUT blocks the first turn until the mcp-memory connection is
    established (avoiding a spurious "graph unreachable"); and ENABLE_TOOL_SEARCH
    loads the memory tools upfront instead of behind a discovery step.
    """
    env = dict(os.environ if base_env is None else base_env)
    env["CLAUDE_CONFIG_DIR"] = config_dir
    env["MCP_TIMEOUT"] = _MCP_STARTUP_TIMEOUT_MS
    env["ENABLE_TOOL_SEARCH"] = _ENABLE_TOOL_SEARCH
    env[DREAM_SESSION_ENV] = "1"
    return env


def _model_token(model_id: str) -> str:
    """Reduce a model id to a stable family and version token (e.g. claude-haiku-4-5)."""
    match = re.search(r"claude-[a-z]+-\d+(?:-\d{1,2})?(?!\d)", model_id.lower())
    return match.group(0) if match else model_id.lower()


def _model_matches(model_id: str, usage_keys: list[str]) -> bool:
    """Return True if any reported model-usage key is the expected model family and version."""
    token = _model_token(model_id)
    return any(_model_token(key) == token for key in usage_keys)


def parse_dream_result(stdout: str, *, expected_model: str) -> SpawnResult:
    """Extract the distilled result and metrics from a ``claude -p`` stream-json transcript.

    The result is the transcript's final ``type: result`` event.

    Raises:
        RuntimeError: if the transcript is malformed, reports an error, or the model
            that actually ran is not the expected one (guards a silent Opus remap).
    """
    payload = _final_result_event(stdout)
    if payload.get("is_error"):
        raise RuntimeError("dream agent reported an error")

    result = payload.get("result")
    if not isinstance(result, str) or not result.strip():
        raise RuntimeError("dream agent returned no findings")

    usage = payload.get("modelUsage")
    usage_keys = list(usage) if isinstance(usage, dict) else []
    if not _model_matches(expected_model, usage_keys):
        raise RuntimeError("dream ran on an unexpected model")

    raw_totals = payload.get("usage")
    totals = raw_totals if isinstance(raw_totals, dict) else {}
    return {
        "text": result,
        "ok": True,
        "duration_ms": _as_int(payload.get("duration_ms")),
        "num_turns": _as_int(payload.get("num_turns")),
        "cost_usd": _as_float(payload.get("total_cost_usd")),
        "input_tokens": _as_int(totals.get("input_tokens")),
        "output_tokens": _as_int(totals.get("output_tokens")),
        "cache_read_tokens": _as_int(totals.get("cache_read_input_tokens")),
        "cache_creation_tokens": _as_int(totals.get("cache_creation_input_tokens")),
        "error_type": None,
    }


def _final_result_event(stdout: str) -> dict[str, object]:
    """Return the last ``type: result`` event of a stream-json transcript."""
    final: dict[str, object] | None = None
    for line in stdout.splitlines():
        event = _parse_event(line)
        if event is not None and event.get("type") == "result":
            final = event
    if final is None:
        raise RuntimeError("dream agent returned malformed output")
    return final


def _assistant_messages(stdout: str) -> list[dict[str, object]]:
    """Return every completed assistant message of a ``pi --mode json`` transcript."""
    messages: list[dict[str, object]] = []
    for line in stdout.splitlines():
        event = _parse_event(line)
        message = event.get("message") if event and event.get("type") == "message_end" else None
        if isinstance(message, dict) and message.get("role") == "assistant":
            messages.append(message)
    return messages


def _message_text(message: dict[str, object]) -> str:
    """Join the text blocks of an assistant message."""
    content = message.get("content")
    blocks = content if isinstance(content, list) else []
    return "".join(
        str(block.get("text")) for block in blocks if isinstance(block, dict) and block.get("type") == "text"
    )


def _compaction_usages(stdout: str) -> list[object]:
    """Return the usage of every completed compaction in a ``pi --mode json`` transcript."""
    usages: list[object] = []
    for line in stdout.splitlines():
        event = _parse_event(line)
        result = event.get("result") if event and event.get("type") == "compaction_end" else None
        if isinstance(result, dict):
            usages.append(result.get("usage"))
    return usages


def _sum_usage(usages: list[object], *path: str) -> float | None:
    """Sum a numeric usage field over the usage records, or None if none reports it."""
    values: list[float] = []
    for usage in usages:
        node = usage
        for key in path:
            node = node.get(key) if isinstance(node, dict) else None
        if (value := _as_float(node)) is not None:
            values.append(value)
    return sum(values) if values else None


def parse_pi_result(stdout: str, *, duration_ms: int) -> SpawnResult:
    """Extract the distilled result and summed metrics from a ``pi --mode json`` transcript.

    The result is the last assistant message. Pi reports usage per message and per completed
    compaction, so the metrics are summed over both and ``duration_ms`` is the caller's wall clock.

    Raises:
        RuntimeError: if the transcript has no assistant message, or the last one ended in an error,
            an abort or a truncation (an earlier error that pi retried past is not a failure) or carries no text.
    """
    messages = _assistant_messages(stdout)
    if not messages:
        raise RuntimeError("dream agent returned malformed output")
    if messages[-1].get("stopReason") in {"error", "aborted", "length"}:
        raise RuntimeError("dream agent reported an error")
    text = _message_text(messages[-1])
    if not text.strip():
        raise RuntimeError("dream agent returned no findings")
    usages = [message.get("usage") for message in messages] + _compaction_usages(stdout)
    return {
        "text": text,
        "ok": True,
        "duration_ms": duration_ms,
        "num_turns": len(messages),
        "cost_usd": _sum_usage(usages, "cost", "total"),
        "input_tokens": _as_int(_sum_usage(usages, "input")),
        "output_tokens": _as_int(_sum_usage(usages, "output")),
        "cache_read_tokens": _as_int(_sum_usage(usages, "cacheRead")),
        "cache_creation_tokens": _as_int(_sum_usage(usages, "cacheWrite")),
        "error_type": None,
    }


def _parse_event(line: str) -> dict[str, object] | None:
    """Parse one stream-json line into an event dict, or None for a blank or non-event line."""
    try:
        event = json.loads(line)
    except json.JSONDecodeError:
        return None
    return event if isinstance(event, dict) else None


def _as_int(value: object) -> int | None:
    """Coerce a numeric payload field to int, or None if absent or non-numeric."""
    return int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _as_float(value: object) -> float | None:
    """Coerce a numeric payload field to float, or None if absent or non-numeric."""
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


_LOGGED_OUTPUT_BYTES = 2048
_STREAM_LINE_LIMIT_BYTES = 16 * 1024 * 1024
_MEMORY_TOOL_PREFIX = "mcp__memory__"
_PROGRESS_ARG_CHARS = 40
_OBSERVATION_TEXT_ARGS = frozenset({"observation", "newText", "oldText"})


def _short_args(tool_input: object) -> str:
    """Render a tool call's arguments as a short line: scalars as-is, collections by size, observation text omitted."""
    if not isinstance(tool_input, dict):
        return ""
    parts = [
        f"[{len(value)}]" if isinstance(value, (list, dict)) else str(value)[:_PROGRESS_ARG_CHARS]
        for key, value in tool_input.items()
        if key not in _OBSERVATION_TEXT_ARGS
    ]
    return " ".join(parts)


def _tool_calls(event: dict[str, object]) -> list[tuple[object, object]]:
    """Return the (tool name, arguments) of every tool call in one claude stream-json or pi json event."""
    if event.get("type") == "tool_execution_start":
        return [(event.get("toolName"), event.get("args"))]
    message = event.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    blocks = content if isinstance(content, list) else []
    return [(b.get("name"), b.get("input")) for b in blocks if isinstance(b, dict) and b.get("type") == "tool_use"]


_turn_message_id: object = None


def _starts_turn(event: dict[str, object]) -> bool:
    """Return whether one event starts an agent turn: a pi turn start, or a claude message with a new id."""
    global _turn_message_id  # ruff: ignore[global-statement]
    if event.get("type") == "turn_start":
        return True
    message = event.get("message")
    if event.get("type") != "assistant" or not isinstance(message, dict) or message.get("id") == _turn_message_id:
        return False
    _turn_message_id = message.get("id")
    return True


# The running or latest pass's agent session as the lines a user follows, cleared when a pass is claimed.
_session_lines: list[str] = []


def session_lines(start: int) -> list[str]:
    """Return the session lines of the running or latest pass from ``start`` on."""
    return _session_lines[start:]


def _render_event(event: dict[str, object]) -> list[str]:
    """Render one agent event as session lines: its assistant text, then a ``> tool args`` line per tool call."""
    message = event.get("message")
    is_assistant = event.get("type") == "assistant" or (
        event.get("type") == "message_end" and isinstance(message, dict) and message.get("role") == "assistant"
    )
    text = _message_text(message).strip() if is_assistant and isinstance(message, dict) else ""
    calls = [
        f"> {str(name).removeprefix(_MEMORY_TOOL_PREFIX)} {_short_args(args)}".rstrip()
        for name, args in _tool_calls(event)
    ]
    return [text, *calls] if text else calls


def _record_progress(line: str) -> None:
    """Record every agent turn and memory tool call in one agent output line on the dream status and session."""
    event = _parse_event(line)
    if event:
        _session_lines.extend(_render_event(event))
    if event and _starts_turn(event):
        dream_status.record_turn()
    for name, tool_input in _tool_calls(event) if event else []:
        if isinstance(name, str) and name.startswith(_MEMORY_TOOL_PREFIX):
            tool = name.removeprefix(_MEMORY_TOOL_PREFIX)
            dream_status.record_progress(tool, _short_args(tool_input), mutating=tool in MUTATING_TOOLS)


async def _read_stream(proc: asyncio.subprocess.Process, lines: list[str]) -> tuple[str, bytes]:
    """Read the agent's stdout line by line into ``lines``, recording progress, and return stdout plus stderr."""
    assert proc.stdout is not None
    assert proc.stderr is not None
    stderr = asyncio.ensure_future(proc.stderr.read())
    try:
        async for raw in proc.stdout:
            line = raw.decode(errors="replace")
            lines.append(line)
            _record_progress(line)
        await proc.wait()
        return "".join(lines), await stderr
    finally:
        stderr.cancel()


def _is_auth_failure(stdout: str, stderr: str) -> bool:
    """Return whether the agent's stderr or an error result event reports a failed authentication."""
    errors = [stderr]
    for line in stdout.splitlines():
        event = _parse_event(line)
        if event is not None and event.get("type") == "result" and event.get("is_error"):
            errors.append(str(event.get("result")))
    return any(_AUTH_FAILURE.search(error) for error in errors)


class DreamAgentError(RuntimeError):
    """The dream agent run failed, with a stable ``error_type`` code for telemetry."""

    error_type = "agent_exit"


class DreamAuthError(DreamAgentError):
    """The dream agent exited because it could not authenticate."""

    error_type = "auth_failed"


class DreamModelNotFoundError(DreamAgentError):
    """The dream agent exited because it could not find the configured model."""

    error_type = "model_not_found"


class DreamTimeoutError(DreamAgentError):
    """The dream agent ran past its timeout and was killed."""

    error_type = "timeout"


async def _spawn_agent(
    command: list[str],
    *,
    env: dict[str, str] | None = None,
    timeout: float,
    transcript: list[str] | None = None,
) -> str:
    """Spawn the dream agent, recording its memory tool calls as it streams, and return its stdout.

    Kills the agent on timeout. Every stdout line is appended to ``transcript`` as it arrives,
    so the caller keeps the partial output of a failed run.
    """
    lines = transcript if transcript is not None else []
    proc = await asyncio.create_subprocess_exec(
        *command,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=env,
        limit=_STREAM_LINE_LIMIT_BYTES,
    )
    try:
        stdout, stderr = await asyncio.wait_for(_read_stream(proc, lines), timeout=timeout)
    except TimeoutError as exc:
        proc.kill()
        await proc.wait()
        raise DreamTimeoutError("dream timed out") from exc
    if proc.returncode != 0:
        logger.error(
            "dream agent exited %s\nstderr: %s\nstdout: %s",
            proc.returncode,
            stderr.decode(errors="replace")[-_LOGGED_OUTPUT_BYTES:],
            stdout[-_LOGGED_OUTPUT_BYTES:],
        )
        if _is_auth_failure(stdout, stderr.decode(errors="replace")):
            raise DreamAuthError("dream agent failed to authenticate")
        if _MODEL_NOT_FOUND.search(stderr.decode(errors="replace")):
            raise DreamModelNotFoundError("dream agent could not find the model")
        raise DreamAgentError("dream agent exited with an error")
    return stdout


def _failed_spawn(message: str, error_type: str) -> SpawnResult:
    """Build a failed SpawnResult carrying the handled-failure message in ``text`` and its code in ``error_type``."""
    return {
        "text": message,
        "ok": False,
        "duration_ms": None,
        "num_turns": None,
        "cost_usd": None,
        "input_tokens": None,
        "output_tokens": None,
        "cache_read_tokens": None,
        "cache_creation_tokens": None,
        "error_type": error_type,
    }


def _remember_metrics(result: SpawnResult) -> str:
    """Stash the spawn's metrics for the pass being run and return its audit text."""
    global _pass_metrics, _pass_error_type  # ruff: ignore[global-statement]
    _pass_error_type = result["error_type"]
    _pass_metrics = {
        "duration_ms": result["duration_ms"],
        "num_turns": result["num_turns"],
        "cost_usd": result["cost_usd"],
        "input_tokens": result["input_tokens"],
        "output_tokens": result["output_tokens"],
        "cache_read_tokens": result["cache_read_tokens"],
        "cache_creation_tokens": result["cache_creation_tokens"],
    }
    return result["text"]


def _record_failure(audit: str, error_type: str) -> str:
    """Stash the handled failure's code for the pass being run and return its audit text."""
    global _pass_error_type  # ruff: ignore[global-statement]
    _pass_error_type = error_type
    return audit


def _parse_logging_rejection(parse: Callable[[str], SpawnResult], stdout: str) -> SpawnResult:
    """Parse the agent transcript, logging its captured output and returning a failed result on a rejection."""
    try:
        return parse(stdout)
    except RuntimeError as exc:
        logger.exception("dream agent output rejected\nstdout: %s", stdout[-_LOGGED_OUTPUT_BYTES:])
        return _failed_spawn(str(exc), "output_rejected")


async def _spawn_with_auth_fallback(
    build_command: Callable[[bool], list[str]],
    *,
    env: dict[str, str],
    timeout: float,
    transcript: list[str],
) -> str:
    """Spawn the ``--bare`` agent, retrying once without ``--bare`` if it fails to authenticate."""
    try:
        return await _spawn_agent(build_command(True), env=env, timeout=timeout, transcript=transcript)
    except DreamAuthError:
        logger.warning("dream --bare run failed to authenticate, retrying without --bare")
        transcript.clear()
        return await _spawn_agent(build_command(False), env=env, timeout=timeout, transcript=transcript)


async def _save_transcript(spec: PassSpec, transcript: list[str]) -> None:
    """Save the pass's prompt and agent output beside the backups when backups are enabled, logging a failure."""
    if not get_backup_enabled():
        return
    try:
        await asyncio.to_thread(backup.save_transcript, spec.tier, spec.prompt, "".join(transcript))
    except OSError:
        logger.exception("dream transcript save failed")


async def _run_isolated_agent(
    build_command: Callable[[str, str, bool], list[str]],
    *,
    claude_bin: str,
    model: str,
    spec: PassSpec,
) -> SpawnResult:
    """Spawn a hermetic headless claude agent and return its parsed result.

    Spawns in a throwaway
    tempdir holding the mcp-config and an isolated CLAUDE_CONFIG_DIR (no user
    hooks). ``build_command`` receives the claude binary and mcp-config
    path and whether to run ``--bare``. A ``--bare`` run that fails to authenticate is retried
    once without it. All failures surface as an ``ok=False`` result whose message is in
    ``text``; the tempdir is always cleaned up. The prompt and the agent's output, partial on failure,
    are saved as a transcript of the pass's tier.
    """
    work_dir = tempfile.mkdtemp(prefix="mcp-memory-dream-")
    work_path = Path(work_dir)
    config_path = work_path / "mcp-config.json"
    isolated_config_dir = work_path / "config"
    transcript: list[str] = []
    try:
        config_path.write_text(json.dumps(build_mcp_config(get_memory_url())), encoding="utf-8")
        isolated_config_dir.mkdir()
        (isolated_config_dir / "settings.json").write_text(json.dumps(AGENT_SETTINGS), encoding="utf-8")
        stdout = await _spawn_with_auth_fallback(
            lambda bare: build_command(claude_bin, str(config_path), bare),
            env=build_spawn_env(str(isolated_config_dir)),
            timeout=spec.timeout,
            transcript=transcript,
        )
        return _parse_logging_rejection(lambda out: parse_dream_result(out, expected_model=model), stdout)
    except DreamAgentError as exc:
        return _failed_spawn(str(exc), exc.error_type)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
        await _save_transcript(spec, transcript)


@dataclass(frozen=True)
class PassSpec:
    """What one dream pass asks of a backend: its tier, advisory operation cap, timeout and heavy audit."""

    heavy: bool
    limit: int
    timeout: float
    audit: str = ""
    turns: str = ""

    @property
    def tier(self) -> str:
        """The tier's name."""
        if self.turns:
            return "distill"
        return "heavy" if self.heavy else "light"

    @property
    def prompt(self) -> str:
        """The tier's ritual prompt with its cap filled in."""
        if self.turns:
            return DISTILL_RITUAL.format(turns=self.turns)
        if self.heavy:
            return _heavy_dream_prompt(self.limit, self.audit)
        return DREAM_RITUAL.format(max_votes=self.limit, gc_floor=GC_DOWNVOTE_FLOOR)

    @property
    def disallowed(self) -> tuple[str, ...]:
        """The tier's denied tools."""
        if self.turns:
            return DISTILL_DISALLOWED_TOOLS
        return HEAVY_DREAM_DISALLOWED_TOOLS if self.heavy else DREAM_DISALLOWED_TOOLS


async def _run_claude_pass(claude_bin: str, spec: PassSpec) -> SpawnResult:
    """Run one pass through ``claude -p``."""
    model = get_dream_heavy_model() if spec.heavy else get_dream_model()
    rules = load_dream_rules()

    def build_command(claude_bin: str, config_path: str, bare: bool) -> list[str]:
        if spec.turns:
            return _build_curation_command(
                claude_bin=claude_bin,
                model=model,
                mcp_config_path=config_path,
                prompt=spec.prompt,
                disallowed=spec.disallowed,
                rules=rules,
                bare=bare,
            )
        if spec.heavy:
            return build_heavy_dream_command(
                claude_bin=claude_bin,
                model=model,
                mcp_config_path=config_path,
                max_ops=spec.limit,
                audit=spec.audit,
                rules=rules,
                bare=bare,
            )
        return build_dream_command(
            claude_bin=claude_bin,
            model=model,
            mcp_config_path=config_path,
            max_votes=spec.limit,
            rules=rules,
            bare=bare,
        )

    return await _run_isolated_agent(build_command, claude_bin=claude_bin, model=model, spec=spec)


async def _run_claude_fallback(spec: PassSpec, reason: str, error_type: str) -> SpawnResult:
    """Run one pass through ``claude -p`` in place of pi, as an ``ok=False`` result if claude is not installed."""
    if claude_bin := _claude_bin():
        return await _run_claude_pass(claude_bin, spec)
    return _failed_spawn(f"dream unavailable: {reason} and claude CLI not found", error_type)


async def _run_pi_pass(pi_bin: str, spec: PassSpec) -> SpawnResult:
    """Run one pass through ``pi -p`` in the persistent dream agent directory."""
    agent_dir, user_dir = get_dream_agent_dir(), get_pi_agent_dir()
    try:
        _prepare_pi_agent_dir(agent_dir, user_dir, get_memory_url())
    except (OSError, TypeError, ValueError):
        logger.exception("dream agent directory setup failed: %s", agent_dir)
        return _failed_spawn("dream agent directory setup failed", "setup_failed")
    model = _resolve_pi_model(heavy=spec.heavy, agent_dir=agent_dir, user_dir=user_dir)
    if model is None:
        return await _run_claude_fallback(spec, "no pi model configured", "no_backend")
    command = build_pi_command(
        pi_bin=pi_bin,
        model=model,
        prompt=spec.prompt,
        disallowed=spec.disallowed,
        extensions=get_dream_pi_extensions(),
        rules=load_dream_rules(user_dir),
    )
    started = time.monotonic()
    transcript: list[str] = []
    try:
        stdout = await _spawn_agent(
            command,
            env={**os.environ, "PI_CODING_AGENT_DIR": str(agent_dir), DREAM_SESSION_ENV: "1"},
            timeout=spec.timeout,
            transcript=transcript,
        )
        return _parse_logging_rejection(
            lambda out: parse_pi_result(out, duration_ms=round((time.monotonic() - started) * 1000)), stdout
        )
    except DreamModelNotFoundError:
        logger.warning(
            "pi could not find dream model %s, add its provider extension to dream_pi_extensions in %s",
            model,
            get_config_path(),
        )
        return await _run_claude_fallback(spec, "pi model not found", "model_not_found")
    except DreamAgentError as exc:
        return _failed_spawn(str(exc), exc.error_type)
    finally:
        await _save_transcript(spec, transcript)


@dataclass(frozen=True)
class DreamBackend:
    """A CLI that can run a dream pass: its binary and how it runs a ``PassSpec`` to a ``SpawnResult``."""

    binary: str
    run: Callable[[str, PassSpec], Awaitable[SpawnResult]]


_NO_BACKEND = "pi CLI not found and claude CLI not found"


def _select_backend() -> DreamBackend | None:
    """Return the pi backend when pi is installed, else the claude backend, else None."""
    if pi_bin := _pi_bin():
        return DreamBackend(pi_bin, _run_pi_pass)
    if claude_bin := _claude_bin():
        return DreamBackend(claude_bin, _run_claude_pass)
    return None


def heavy_dreaming_runnable() -> bool:
    """Return True when the heavy tier is enabled and a pi or claude backend is installed."""
    return get_dream_heavy_enabled() and _select_backend() is not None


async def _run_pass(spec: PassSpec) -> SpawnResult:
    """Run one dream pass through the selected backend, as an ``ok=False`` result if none is installed."""
    backend = _select_backend()
    if backend is None:
        return _failed_spawn(f"dream unavailable: {_NO_BACKEND}", "no_backend")
    return await backend.run(backend.binary, spec)


async def run_dream_pass() -> str:
    """Run one downvote-only curation pass in a throwaway agent, returning its audit."""
    result = await _run_pass(PassSpec(heavy=False, limit=get_dream_max_votes(), timeout=get_dream_timeout()))
    return _remember_metrics(result)


def _distill_turns_text(turns: list[CapturedTurn]) -> str:
    """Render queued turns for the distill prompt."""
    return "\n\n".join(f"[{turn.project}]\nuser: {turn.prompt}\nassistant: {turn.reply}" for turn in turns)


def _read_queued_turns() -> list[CapturedTurn]:
    db = open_readonly(get_db_path())
    try:
        return db.capture.pending(_DISTILL_MAX_TURNS)
    finally:
        db.connection.close()


def _purge_queued_turns(turns: list[CapturedTurn]) -> None:
    db = open_writable(get_db_path())
    try:
        db.capture.purge([turn.id for turn in turns])
    finally:
        db.connection.close()


async def run_distill_pass() -> str:
    """Run one pass that turns queued conversation turns into observations, then clears them, returning its audit."""
    turns = await asyncio.to_thread(_read_queued_turns)
    if not turns:
        return "nothing queued"
    result = await _run_pass(
        PassSpec(heavy=False, limit=len(turns), timeout=get_dream_timeout(), turns=_distill_turns_text(turns))
    )
    if result["ok"]:
        await asyncio.to_thread(_purge_queued_turns, turns)
    return _remember_metrics(result)


def _with_prepass(text: str, prepass: list[str]) -> str:
    """Join the code pre-pass audit lines to the agent text: before it on success, after it on failure."""
    if not prepass:
        return text
    lines = [text, *prepass] if text.startswith("dream ") else [*prepass, text]
    return "\n".join(lines)


async def run_heavy_dream_pass() -> str:
    """Run one structural-review heavy curation pass in a throwaway agent, returning its audit."""
    max_ops = get_dream_heavy_max_ops()
    try:
        if get_backup_enabled():
            await asyncio.to_thread(backup.backup_database)
    except (OSError, sqlite3.Error):
        logger.exception("heavy dream backup failed")
        return _record_failure("dream backup failed", "backup_failed")
    try:
        issues = IssueStates()
        prepass = await asyncio.to_thread(_dream_prepass, issues)
    except (OSError, sqlite3.Error):
        logger.exception("heavy dream prepass failed")
        return _record_failure("dream prepass failed", "prepass_failed")
    try:
        audit = await asyncio.to_thread(_heavy_dream_audit, max_ops, issues)
        result = await _run_pass(PassSpec(heavy=True, limit=max_ops, timeout=get_dream_heavy_timeout(), audit=audit))
    except Exception as exc:
        logger.exception("heavy dream failed")
        return _with_prepass(_record_failure(f"dream failed: {type(exc).__name__}", type(exc).__name__), prepass)
    return _with_prepass(_remember_metrics(result), prepass)


@dataclass(frozen=True)
class TierSpec:
    """What varies between the light and heavy dream tiers.

    Each getter is a thunk so it resolves the underlying config at call time,
    which keeps the idle threshold live-configurable and keeps tests able to
    monkeypatch the config functions the thunks call.
    """

    name: str
    enabled_getter: Callable[[], bool]
    idle_getter: Callable[[], float]
    poll_getter: Callable[[], float]
    run_pass: Callable[[], Awaitable[str]]


def _pass_succeeded(audit: str) -> bool:
    """Return whether a dream audit describes a real pass rather than a handled failure.

    Every handled-failure return string from the spawn stack begins with "dream ",
    which a genuine audit (demotion lines or "nothing demoted") never does.
    """
    return not audit.startswith("dream ")


# Global single-flight guard: at most one dream (light OR heavy, scheduled OR
# manual) runs at a time. A plain bool suffices because every tier watcher and
# every manual trigger runs in the one mcp-memory event loop, so a check-and-set
# with no await in between is atomic - and unlike a module-level asyncio.Lock it
# does not bind to a single event loop (tests each run on a fresh loop).
_dream_running = False
# PID and release token of the interactive heavy dream session holding the slot, if any.
_session_holder: tuple[int, str] | None = None
# Manual triggers spawn a background task; hold a reference so it is not garbage
# collected mid-run (asyncio only holds a weak reference to running tasks).
_manual_tasks: set[asyncio.Task[None]] = set()

# Slack (seconds) allowed between a dream pass's own marker reset and when we
# observe it, before an idle-marker touch counts as real user activity. Tied to
# activity._MARKER_THROTTLE_SECONDS (60.0): a self-caused reset can surface up to
# ~60s stale due to the throttled marker write, plus fetch latency. Err large -
# too small a margin misreads the dream's own delayed reset as the user returning,
# re-arming the session early and re-creating the sawtooth that starves the heavy tier.
_SESSION_END_MARGIN_SECONDS = 60.0


@dataclass
class _SessionState:
    """Mutable state of the current idle session, shared across coordinator ticks.

    ``anchor`` is the monotonic instant the current idle session began (None when
    no session is active). ``fired`` names the tiers already fired this session.
    ``last_pass_end`` is the monotonic instant our last pass finished, used to
    attribute a marker reset to the dream itself rather than to the user.
    """

    anchor: float | None = None
    fired: set[str] = field(default_factory=set)
    last_pass_end: float = 0.0


# Single coordinator session state; reset in tests via ``dream._session = _SessionState()``.
_session = _SessionState()


def _pid_alive(pid: int) -> bool:
    """Return whether a process with this PID exists."""
    try:
        os.kill(pid, 0)
    except (ProcessLookupError, OverflowError, ValueError):
        return False
    except PermissionError:
        return True
    return True


def free_stale_session() -> None:
    """Free the single-flight slot if the interactive session holding it has exited."""
    global _dream_running, _session_holder  # ruff: ignore[global-statement]
    if _session_holder is not None and not _pid_alive(_session_holder[0]):
        _session_holder = None
        _dream_running = False


def _claim_dream() -> bool:
    """Claim the single-flight slot, returning False if a dream is already running.

    A slot held by an interactive session whose process has exited is freed first.
    """
    global _dream_running  # ruff: ignore[global-statement]
    free_stale_session()
    if _dream_running:
        return False
    _dream_running = True
    _session_lines.clear()
    return True


def claim_for_session(pid: int) -> dict[str, object]:
    """Hold the single-flight slot for an interactive heavy dream run by process ``pid``.

    Returns a random ``token`` that ``release_session`` needs to free the slot.
    """
    global _session_holder  # ruff: ignore[global-statement]
    if not _claim_dream():
        return {"started": False, "reason": "already running"}
    token = secrets.token_hex(16)
    _session_holder = (pid, token)
    return {"started": True, "token": token}


def release_session(token: str) -> None:
    """Free the single-flight slot if the session holding it claimed it with ``token``."""
    global _dream_running, _session_holder  # ruff: ignore[global-statement]
    if _session_holder is not None and token.isascii() and secrets.compare_digest(_session_holder[1], token):
        _session_holder = None
        _dream_running = False


_pass_metrics: dream_status.PassMetrics = {}
_pass_error_type: str | None = None


async def _run_claimed(spec: TierSpec) -> None:
    """Run one already-claimed pass: record start, run, record outcome, release the slot.

    The caller MUST have claimed the slot via ``_claim_dream`` first; this always
    releases it. ``record_pass_start`` / ``record_pass`` bracket the run so the
    visualiser can show the pass as in flight. Stamping ``_session.last_pass_end``
    here - the single chokepoint shared by the scheduled and manual paths - is what
    lets the coordinator tell the dream's own marker reset from real user activity.
    """
    global _dream_running, _pass_metrics, _pass_error_type  # ruff: ignore[global-statement]
    dream_status.record_pass_start(spec.name)
    _pass_metrics = {}
    _pass_error_type = None
    started = time.monotonic()
    audit = ""
    error_type: str | None = None
    try:
        audit = await spec.run_pass()
    except Exception as exc:
        logger.exception("%s dream pass failed", spec.name)
        error_type = type(exc).__name__
        dream_status.record_pass(str(exc), ok=False, tier=spec.name, metrics=_pass_metrics)
    else:
        logger.info("%s dream: %s", spec.name, audit)
        dream_status.record_pass(audit, ok=_pass_succeeded(audit), tier=spec.name, metrics=_pass_metrics)
    finally:
        telemetry.report_dream(
            spec.name,
            ok=error_type is None and _pass_succeeded(audit),
            duration_ms=round((time.monotonic() - started) * 1000),
            error_type=error_type or _pass_error_type,
            operations=Counter(op["action"] for op in dream_status.parse_operations(audit)),
            metrics=_pass_metrics,
        )
        _dream_running = False
        _session.last_pass_end = time.monotonic()


async def _run_guarded(spec: TierSpec) -> bool:
    """Run one pass under the single-flight guard, returning whether it actually ran."""
    if not _claim_dream():
        return False
    await _run_claimed(spec)
    return True


def _due_tiers(state: _SessionState, now: float, idle: float, tiers: list[TierSpec]) -> list[TierSpec]:
    """Observe one (now, idle) sample: update the session and return the tiers due to fire.

    A pure, synchronous decision function - the tricky session-detection logic lives
    here, driven only by explicit inputs, so it is trivially unit-testable.

    ``idle`` is a wall-clock duration; ``now`` and ``state.last_pass_end`` are
    monotonic instants, so ``implied_activity = now - idle`` is a monotonic instant -
    only monotonic-vs-monotonic comparisons, no wall/monotonic mix. ``tiers`` must be
    the enabled tiers; the smallest idle threshold establishes the session.
    """
    implied_activity = now - idle
    session_ended = implied_activity > state.last_pass_end + _SESSION_END_MARGIN_SECONDS
    if state.anchor is not None and session_ended:
        state.anchor = None
        state.fired.clear()
    if state.anchor is None:
        if not tiers or idle < min(spec.idle_getter() for spec in tiers):
            return []
        state.anchor = now - idle
    genuine_idle = now - state.anchor
    return sorted(
        (spec for spec in tiers if spec.name not in state.fired and genuine_idle >= spec.idle_getter()),
        key=lambda spec: spec.idle_getter(),
    )


async def _coordinator_tick() -> None:
    """Fetch idle once, then run every tier the session says is due, at most once each.

    A tier is added to ``_session.fired`` only after a successful guard claim, so a
    tick blocked by the single-flight guard simply retries the tier next poll.
    """
    idle = activity.idle_seconds()
    now = time.monotonic()
    for spec in _due_tiers(_session, now, idle, _enabled_tiers()):
        if await _run_guarded(spec):
            _session.fired.add(spec.name)


# Every field is wrapped in a lambda (not passed as a direct reference) so the
# module-level name resolves at call time. A direct reference would freeze the
# original function object, defeating the runtime config the getters read and the
# monkeypatching the tests rely on.
_LIGHT_TIER = TierSpec(
    name="light",
    enabled_getter=lambda: get_dream_enabled(),  # ruff: ignore[unnecessary-lambda]
    idle_getter=lambda: get_dream_idle_seconds(),  # ruff: ignore[unnecessary-lambda]
    poll_getter=lambda: get_dream_poll_seconds(),  # ruff: ignore[unnecessary-lambda]
    run_pass=lambda: run_dream_pass(),  # ruff: ignore[unnecessary-lambda]
)

# The heavy tier fires once per idle session at a longer genuine-idle threshold,
# measured from the session's true start. Because the light tier now fires only
# once per session, its own marker reset no longer caps the idle clock, so the
# clock climbs freely to the heavy threshold.
_HEAVY_TIER = TierSpec(
    name="heavy",
    enabled_getter=lambda: get_dream_heavy_enabled(),  # ruff: ignore[unnecessary-lambda]
    idle_getter=lambda: get_dream_heavy_idle_seconds(),  # ruff: ignore[unnecessary-lambda]
    poll_getter=lambda: get_dream_heavy_poll_seconds(),  # ruff: ignore[unnecessary-lambda]
    run_pass=lambda: run_heavy_dream_pass(),  # ruff: ignore[unnecessary-lambda]
)

_DISTILL_TIER = TierSpec(
    name="distill",
    enabled_getter=lambda: get_capture_enabled(),  # ruff: ignore[unnecessary-lambda]
    idle_getter=lambda: get_dream_idle_seconds(),  # ruff: ignore[unnecessary-lambda]
    poll_getter=lambda: get_dream_poll_seconds(),  # ruff: ignore[unnecessary-lambda]
    run_pass=lambda: run_distill_pass(),  # ruff: ignore[unnecessary-lambda]
)

_ALL_TIERS = (_LIGHT_TIER, _HEAVY_TIER, _DISTILL_TIER)


def _enabled_tiers() -> list[TierSpec]:
    """Return the dream tiers whose enabled flag is currently set."""
    return [spec for spec in _ALL_TIERS if spec.enabled_getter()]


_TIERS_BY_NAME = {spec.name: spec for spec in _ALL_TIERS}


def trigger_dream(tier: str) -> dict[str, object]:
    """Kick off a manual dream pass of ``tier`` as a background task.

    Runs regardless of the tier's enabled flag (that flag only gates the autonomous
    scheduler), but still requires the pi or claude CLI and respects the single-flight
    guard. Returns ``{"started": bool, "reason": str}`` immediately - the pass itself
    runs in the background and the visualiser reflects it via the running indicator.
    """
    spec = _TIERS_BY_NAME.get(tier)
    if spec is None:
        return {"started": False, "reason": "unknown tier"}
    if _select_backend() is None:
        return {"started": False, "reason": _NO_BACKEND}
    if not _claim_dream():
        return {"started": False, "reason": "already running"}
    task = asyncio.create_task(_run_claimed(spec))
    _manual_tasks.add(task)
    task.add_done_callback(_manual_tasks.discard)
    return {"started": True}


async def _coordinator_loop() -> None:
    """Poll and coordinate dream passes for whichever tiers are enabled.

    One loop drives both tiers, so it polls at the finest enabled cadence and the
    per-session decision (which tier is due, when the session ended) is made by
    ``_due_tiers`` each tick.
    """
    tiers = _enabled_tiers()
    poll = min(spec.poll_getter() for spec in tiers)
    while True:
        await asyncio.sleep(poll)
        await _coordinator_tick()


def start_coordinator() -> asyncio.Task[None] | None:
    """Snapshot tier config for the visualiser and start the dream coordinator if it can run.

    The coordinator starts only when the pi or claude CLI it would spawn is present AND at
    least one tier is enabled; otherwise it would poll forever with every pass
    no-opping, so None is returned. The caller owns the returned task and cancels it
    on shutdown.
    """
    # Snapshot tier config on every boot so the visualiser reflects current
    # enabled/disabled state even when autonomous dream scheduling is off.
    for spec in _ALL_TIERS:
        dream_status.record_startup(
            tier=spec.name,
            enabled=spec.enabled_getter(),
            idle_threshold_seconds=spec.idle_getter(),
            poll_seconds=spec.poll_getter(),
        )
    if _select_backend() is None or not _enabled_tiers():
        return None
    return asyncio.create_task(_coordinator_loop())
