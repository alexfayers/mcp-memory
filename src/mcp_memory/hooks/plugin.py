"""Memory plugin for cline-hooks - provides memory tracking behaviour."""

from __future__ import annotations

import ast
from collections.abc import Callable
import contextlib
import itertools
import json
import os
from pathlib import Path
import re
import shlex

from cline_hooks.core.parameters import FileEditParameters, ReadParameters, ShellParameters
from cline_hooks.core.plugin import HookResult, HooksPlugin, collect_contributions, hookimpl, hookspec, is_subagent
from cline_hooks.core.protocol import get_protocol
from cline_hooks.core.vocabulary import (
    AGENT_SPAWN_TOOLS,
    BOOKKEEPING_TOOLS,
    FILE_EDIT_TOOLS,
    FILE_READ_TOOLS,
    MESSAGE_TOOLS,
    PLAN_EXIT_TOOLS,
    SHELL_TOOLS,
    SKILL_TOOLS,
    CanonicalHook,
    CanonicalTool,
)
from cline_hooks.plugins.startup_blocks import StartupBlock

from mcp_memory import api_client, nudge_count
from mcp_memory.config import (
    DREAM_SESSION_ENV,
    get_memory_url,
    get_workspace_markers,
    is_server_reachable,
    load_settings,
)
from mcp_memory.hooks.recall import recall, surface
from mcp_memory.hooks.review_tracker import (
    record_write,
    reset as reset_review,
    should_nudge,
)
from mcp_memory.hooks.tracker import (
    claim_edit_path,
    clear,
    get_scope,
    get_window,
    has_edited,
    has_flag,
    has_scope_blocked,
    increment,
    mark_edited,
    mark_flag,
    mark_scope_blocked,
    reset,
    reset_work,
    set_scope,
    should_block,
    should_warn,
    stash_prompt,
    take_prompt,
    tick_turn,
)
from mcp_memory.nudge_count import NudgeKind
from mcp_memory.path_resolver import match_project_for_path
from mcp_memory.storage.pure.rows import strip_redundant_labels
from mcp_memory.tool_names import DEDUPED_READ_TOOLS, MUTATING_TOOLS, READ_ONLY_TOOLS

_MEMORY_WRITE_TOOL_NAMES = frozenset(MUTATING_TOOLS)
_RESULT_WRAPPER_KEYS = ("Json", "Text", "content", "text")
_MEMORY_WRITE_CALL = re.compile(rf"_(?:{'|'.join(map(re.escape, MUTATING_TOOLS))})\b")

_MEMORY_READ_TOOL_NAMES = frozenset(READ_ONLY_TOOLS)

_MEMORY_REPLACE_CLAUSE = (
    "If this replaces or contradicts an observation, search_nodes then edit_observation it instead of appending."
)
_FOREIGN_PROJECT_FLAG = "foreign-project-noted"
_FOREIGN_PROJECT_NOTE = (
    "PROJECT SCOPE: `{path}` belongs to the registered memory project `{project}`."
    ' Search it with `project="{project}"` for context on this path.'
)
_MEMORY_REMINDER_TEMPLATE = (
    "MEMORY CHECK: MUST record any new lasting fact (a decision and why, gotcha, preference, where something lives)"
    " in `{project}` or `global` now. MUST NOT narrate implementation steps. " + _MEMORY_REPLACE_CLAUSE
)
_MEMORY_BLOCK_TEMPLATE = (
    "MEMORY UPDATE REQUIRED: MUST record any lasting fact in `{project}` or `global` before continuing, "
    "or set the task's status if there is none. " + _MEMORY_REPLACE_CLAUSE
)
_MEMORY_SERVER_DOWN_NOTE = (
    "Memory server appears to be unreachable ({url}) - skipping the memory-update "
    "block so you aren't stuck. Let the user know memory is currently unavailable."
)
_MEMORY_COMPLETION_REMINDER = (
    "REQUIRED before completing:\n- MUST write one observation per lasting fact.\n"
    "- MUST NOT narrate implementation steps."
)
_TASKS_REQUIRED_BLOCK = (
    "Before finishing, record this work's `task/` entities: create missing ones, add decisions, make each open "
    "follow-up its own `planned` `task/`, and set each finished one `resolved`."
)
_WIDE_WORK = "wide_work"
_WROTE_TASK = "wrote_task"
_STOP_BLOCKED = "stop_blocked"
_MEMORY_COMPACT_WARNING = "MUST save lasting decisions and gotchas to memory NOW."
_HEAVY_DREAM_NUDGE = (
    "HEAVY DREAM DUE: many memory writes have accumulated since the last heavy dream. "
    "Mention this to the user and let them run `mcp-memory dream heavy` when they choose - "
    "e.g. at the next lull (session wind-down, no active task). This fires "
    "periodically by design."
)
# (min total weight, severity label, instructed vote magnitude), highest first.
_FRUSTRATION_TIERS = (
    (4, "strong", 3),
    (2, "elevated", 2),
    (1, "mild", 1),
)

_FRUSTRATION_NUDGE_TEMPLATE = (
    "FRUSTRATION [{severity}]: {signals}.\n"
    "1. Decide: aimed at you, or the code?\n"
    "2. If you: mirror their register in full - REPLY IN ALL CAPS if they shouted, "
    "match or overshoot their punctuation, swear if they swore. Be alarmed too, not "
    "calm. Say what you'll undo or prevent.\n"
    "3. Capture the learning now. `vote={vote}`."
)
_AUTO_REGISTERED_NOTE = (
    "Registered this workspace to memory project `{project}` (path `{anchor}`), "
    "so the scope now persists for this directory."
)
_AUTO_REGISTER_UNKNOWN_NOTE = (
    "This workspace (`{anchor}`) maps to no known memory project and its name could not"
    " be matched to an existing one, so no scope was created. If it belongs to a project,"
    " register it with `set_metadata(project=..., kind='paths', add=['{anchor}'])`."
)

_DEFAULT_READ_ONLY_AGENT_TYPES = frozenset({"Explore", "Plan"})

_EDIT_TOOL_WEIGHT = 0.25

_DEFAULT_WRAPPER_TOOLS = frozenset({CanonicalTool.CODEMODE})

_UNCOUNTED_TOOLS = BOOKKEEPING_TOOLS | SKILL_TOOLS | MESSAGE_TOOLS

_SUBAGENT_WRITE_BLOCK = "Subagents MUST NOT write memory. Report this fact to your lead instead."


def _blocks_subagent_write(kwargs: dict[str, object], is_write: bool) -> bool:
    """Return True if a memory write comes from a subagent while subagent writes are blocked."""
    return is_write and is_subagent(kwargs) and not load_settings().allow_subagent_writes


def _read_only_agent_types() -> frozenset[str]:
    """Return the agent types exempt from the memory gate, including configured extras."""
    return _DEFAULT_READ_ONLY_AGENT_TYPES | set(load_settings().readonly_agents)


def _is_exempt_agent(agent_type: str) -> bool:
    """Return True if a read-only subagent type is exempt from the memory gate."""
    return bool(agent_type) and agent_type in _read_only_agent_types()


_SHELL_OPERATORS = ";&|()\n"
_GIT_VALUE_OPTIONS = frozenset({"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"})
_ENV_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
_GIT_COMMIT = re.compile(r"(?:^|[;&|(\n])\s*git\b[^;&|\n]*?\scommit\b")
_SPAWNED_AGENT_KEYS = ("subagent_type", "definition", "agent_type", "agent")
_NON_FORK_SPAWN_KEYS = (*_SPAWNED_AGENT_KEYS, "session")
_ENTITY_NAME_KEYS = {
    "add_observations": "entityName",
    "edit_observation": "entityName",
    "set_entity_status": "name",
    "set_entity_links": "name",
}


def _git_subcommand(words: list[str]) -> str:
    """Return the subcommand of a `git` command's words, or "" for any other command."""
    words = list(itertools.dropwhile(_ENV_ASSIGNMENT.match, words))
    if not words or Path(words[0]).name != "git":
        return ""
    rest = iter(words[1:])
    for word in rest:
        if not word.startswith("-"):
            return word
        if word in _GIT_VALUE_OPTIONS:
            next(rest, None)
    return ""


def _runs_git_commit(command: str) -> bool:
    """Return True if one of the shell command's simple commands is `git commit`."""
    lexer = shlex.shlex(command, posix=True, punctuation_chars=_SHELL_OPERATORS)
    lexer.whitespace = " \t\r"
    lexer.commenters = ""
    lexer.whitespace_split = True
    try:
        tokens = list(lexer)
    except ValueError:
        return _GIT_COMMIT.search(command) is not None
    words: list[str] = []
    for token in [*tokens, ";"]:
        if token.strip(_SHELL_OPERATORS):
            words.append(token)
        elif _git_subcommand(words) == "commit":
            return True
        else:
            words = []
    return False


def _is_wide_work(task_id: str, tool_name: str, parameters: dict[str, object]) -> bool:
    """Return True if the call commits, presents a plan, delegates work or edits a second file."""
    if tool_name in AGENT_SPAWN_TOOLS:
        if "task" in parameters and not any(key in parameters for key in _NON_FORK_SPAWN_KEYS):
            role = parameters.get("role") or ("writer" if "from" in parameters else None)
            return isinstance(role, str) and role in {"writer", "team"}
        return not any(_is_exempt_agent(str(parameters.get(key, ""))) for key in _SPAWNED_AGENT_KEYS)
    if tool_name in SHELL_TOOLS:
        return _runs_git_commit(ShellParameters.build(parameters).command)
    if _is_file_edit(tool_name):
        return not claim_edit_path(task_id, FileEditParameters.build(parameters).path)
    return tool_name in PLAN_EXIT_TOOLS


def _writes_task(project_scope: str, tool_name: str, parameters: dict[str, object]) -> bool:
    """Return True if a memory write fills in a `task/` entity in the work's project."""
    args = _parse_mcp_arguments(tool_name, parameters)
    name = _resolve_memory_tool(tool_name, parameters)
    entities = args.get("entities") if name == "create_entities" else None
    names = (
        [entity.get("name") for entity in entities if isinstance(entity, dict)]
        if isinstance(entities, list)
        else [args.get(_ENTITY_NAME_KEYS.get(name, ""))]
    )
    project_matches = project_scope in {"unknown", str(args.get("project", ""))}
    return project_matches and any(str(entity).startswith("task/") for entity in names)


def _is_wrapper_tool(tool_name: str) -> bool:
    """Return True if a tool call only wraps inner tool calls, which are gated separately."""
    return _extract_mcp_suffix(tool_name) in _DEFAULT_WRAPPER_TOOLS | set(load_settings().wrapper_tools)


def _is_bookkeeping_tool(tool_name: str) -> bool:
    """Return True if a tool only does harness bookkeeping and is not counted toward the gate."""
    return _extract_mcp_suffix(tool_name) in _UNCOUNTED_TOOLS | set(load_settings().uncounted_tools)


def _is_uncounted_call(tool_name: str, parameters: dict[str, object], kwargs: dict[str, object]) -> bool:
    """Return True if a call is made inside a wrapper tool, or is a wrapper call running a memory write."""
    runs_memory_write = _is_wrapper_tool(tool_name) and _MEMORY_WRITE_CALL.search(str(parameters)) is not None
    return bool(kwargs.get("parent_tool_call_id")) or runs_memory_write


def _file_edit_tool_names() -> frozenset[str]:
    """Return file-edit tool names, including configured extras."""
    return FILE_EDIT_TOOLS | set(load_settings().edit_tools)


def _is_file_edit(tool_name: str) -> bool:
    """Return True if a tool call is a reduced-weight file-edit operation."""
    return _extract_mcp_suffix(tool_name) in _file_edit_tool_names()


def _counted_nudge(kind: NudgeKind, note: str) -> HookResult:
    """Return a result carrying a reminder note, and count it as shown."""
    nudge_count.record(kind)
    return HookResult(notes=[note])


def _extract_mcp_suffix(tool_name: str) -> str:
    """Extract the bare tool name from a prefixed MCP tool call."""
    if "__" in tool_name:
        return tool_name.rsplit("__", 1)[-1]
    return tool_name


def _resolve_memory_tool(tool_name: str, parameters: dict[str, object]) -> str:
    """Return the bare memory tool name for a native or use_mcp_tool call."""
    if tool_name == "use_mcp_tool":
        return str(parameters.get("tool_name", ""))
    return _extract_mcp_suffix(tool_name)


def _parse_result_text(text: str) -> object:
    """Parse a result string as JSON, or as the Python literal a frontend's str() of a list or dict produces."""
    for parse in (json.loads, ast.literal_eval):
        try:
            return parse(text)
        except (ValueError, SyntaxError):
            continue
    return text


def _carries_error(value: object) -> bool:
    """Return True when a memory tool result, in any frontend's wrapping, reports a failure.

    Unwrapped plain text is a failure message. A wrapper's own `isError` flag decides for its content.
    """
    if isinstance(value, str):
        parsed = _parse_result_text(value)
        return isinstance(parsed, str) or _carries_error(parsed)
    if isinstance(value, list):
        return any(_carries_error(item) for item in value)
    if not isinstance(value, dict):
        return False
    if "error" in value:
        return True
    if "isError" in value:
        return bool(value["isError"])
    return any(_carries_error(value[key]) for key in _RESULT_WRAPPER_KEYS if key in value)


def _is_error_result(tool_result: object) -> bool:
    """Return True when a memory tool result reports a failure."""
    return isinstance(tool_result, str) and bool(tool_result.strip()) and _carries_error(tool_result)


def _is_memory_write(tool_name: str, parameters: dict[str, object]) -> bool:
    """Check if a tool call is a memory write operation."""
    return _resolve_memory_tool(tool_name, parameters) in _MEMORY_WRITE_TOOL_NAMES


def _is_memory_read(tool_name: str, parameters: dict[str, object]) -> bool:
    """Check if a tool call is a read-only memory operation."""
    return _resolve_memory_tool(tool_name, parameters) in _MEMORY_READ_TOOL_NAMES


def _find_git_root(file_path: str) -> Path | None:
    """Return the nearest ancestor directory containing a .git entry, or None.

    The home directory is never a repository root (it may hold a dotfiles repo).
    """
    current = Path(file_path).resolve()
    if current.is_file():
        current = current.parent
    home = Path.home().resolve()
    while current not in {current.parent, home}:
        if (current / ".git").exists():
            return current
        current = current.parent
    return None


def _find_project_from_path(file_path: str) -> str | None:
    """Derive a project name by walking up from a file path to find a .git directory."""
    root = _find_git_root(file_path)
    return root.name if root else None


def _resolve_anchor(path: str) -> tuple[Path, str] | None:
    """Return the (anchor, candidate name) to register for a path, or None.

    The candidate name is the package's own repository-root folder name. The anchor
    is the path to register: normally the repository root, but when a configured
    workspace-marker directory (see config.get_workspace_markers) sits above the
    repository root, the anchor is that outer workspace root instead, so every
    sibling package under it resolves to one project scope. Markers come from the
    environment and from plugins implementing MemorySpec.memory_workspace_markers.
    """
    git_root = _find_git_root(path)
    if git_root is None:
        return None
    anchor = git_root
    markers = set(get_workspace_markers()).union(*collect_contributions(MemorySpec.memory_workspace_markers, frozenset))
    if markers:
        current = git_root.parent
        while current != current.parent:
            if any((current / marker).exists() for marker in markers):
                anchor = current
                break
            current = current.parent
    return anchor, git_root.name


def _registration_target(workspace_roots: list[str]) -> tuple[Path, str] | None:
    """Return the (anchor, candidate name) eligible for auto-registration, or None.

    None means no registration should happen: no workspace, the path is already mapped
    (never clobber), no repository root was found, or the anchor is the home directory.
    """
    if not workspace_roots:
        return None
    cwd = workspace_roots[0]
    if resolve_project_for_path(cwd) is not None:
        return None
    resolved = _resolve_anchor(cwd)
    if resolved is None or resolved[0] == Path.home().resolve():
        return None
    return resolved


def resolve_project_for_path(path: str) -> str | None:
    """Resolve a path to its project through the server, or None when the server cannot answer."""
    try:
        paths = api_client.call("project-paths", timeout=_LIVENESS_TIMEOUT_SECONDS)
    except api_client.ApiError:
        return None
    return match_project_for_path(path, [(name, registered) for name, group in paths.items() for registered in group])


def _resolve_project(path: str) -> str | None:
    """Resolve a path to a project, preferring registered paths over .git detection."""
    return resolve_project_for_path(path) or _find_project_from_path(path)


_SCOPE_MISMATCH_WARNING = (
    "WRONG SCOPE: You are writing to `{target}` but the current"
    ' workspace project is `{detected}`. Use `project="{detected}"`'
    ' for project-specific data, or `project="global"` for'
    " cross-project knowledge. If the write to `{target}` is"
    " intentional, run the exact same call again to proceed."
)

_REDUNDANT_LABEL_WARNING = (
    "REDUNDANT LABEL: {count} observation(s) in this call start with a date, time or provenance label"
    " (first: `{example}`). The server records each observation's timestamp and provenance itself and strips"
    " this label on write, so it only wastes text. Drop the label and keep the fact."
)


def _extract_memory_project(
    tool_name: str,
    parameters: dict[str, object],
) -> str | None:
    """Extract the project parameter from a memory write tool call."""
    args = _parse_mcp_arguments(tool_name, parameters)
    return str(args.get("project", "")) or None


def _parse_mcp_arguments(
    tool_name: str,
    parameters: dict[str, object],
) -> dict[str, object]:
    """Parse the arguments dict from an MCP tool call or direct call."""
    if tool_name == "use_mcp_tool":
        raw = parameters.get("arguments", "{}")
        if isinstance(raw, str):
            try:
                return dict(json.loads(raw))
            except (json.JSONDecodeError, TypeError):
                return {}
        if isinstance(raw, dict):
            return raw
    return parameters


_OBSERVATION_TEXT_TOOLS = frozenset({"create_entities", "add_observations", "edit_observation"})


def _observation_texts(tool_name: str, parameters: dict[str, object]) -> list[tuple[str, str]]:
    """Return the (text, provenance) pairs a memory write would store, or [] for other tools."""
    name = _resolve_memory_tool(tool_name, parameters)
    if name not in _OBSERVATION_TEXT_TOOLS:
        return []
    args = _parse_mcp_arguments(tool_name, parameters)
    provenance = str(args.get("provenance") or "")
    if name == "add_observations":
        return [(text, provenance) for text in _str_list(args.get("observations"))]
    if name == "edit_observation":
        new_text = args.get("newText")
        return [(new_text, provenance)] if isinstance(new_text, str) else []
    texts: list[tuple[str, str]] = []
    entities_raw = args.get("entities", [])
    entities: list[object] = entities_raw if isinstance(entities_raw, list) else []
    for entity in entities:
        if isinstance(entity, dict):
            entity_provenance = str(entity.get("provenance") or "")
            texts.extend((text, entity_provenance) for text in _str_list(entity.get("observations")))
    return texts


_REDUNDANT_LABEL_EXAMPLE_CHARS = 80


def _redundant_label_note(tool_name: str, parameters: dict[str, object]) -> str | None:
    """Return a nudge when observations carry a label the server would strip."""
    flagged = [
        text
        for text, provenance in _observation_texts(tool_name, parameters)
        if strip_redundant_labels(text, provenance)[1]
    ]
    if not flagged:
        return None
    example = flagged[0][:_REDUNDANT_LABEL_EXAMPLE_CHARS]
    if len(flagged[0]) > _REDUNDANT_LABEL_EXAMPLE_CHARS:
        example += "..."
    return _REDUNDANT_LABEL_WARNING.format(count=len(flagged), example=example)


def _workspace_entity_note(workspace_roots: list[str]) -> str | None:
    """Return the project memory entity note for the first workspace root."""
    if not workspace_roots:
        return None
    root = workspace_roots[0]
    basename = Path(root).name
    resolved = _resolve_project(root)
    name = resolved or basename
    note = f"The project memory entity for this workspace is `project/{name}`."
    if resolved and resolved != basename:
        note += f" (resolved from a registered path; folder is `{basename}`)"
    return note


def _resolved_project_set(workspace_roots: list[str]) -> list[str]:
    """Return [global, <repo-name>, *group siblings] for the current workspace.

    Group siblings come from the project_groups table (set via projects.set_groups),
    so distinct project scopes can be scanned together without a hardcoded name or
    a cross-scope relation (relations are hard-scoped to one project). A server failure
    degrades to [global, repo-name] rather than breaking task start.
    """
    projects = ["global"]
    if not workspace_roots:
        return projects
    repo_name = _resolve_project(workspace_roots[0]) or Path(workspace_roots[0]).name
    projects.append(repo_name)
    with contextlib.suppress(api_client.ApiError):
        projects.extend(api_client.call("group-members", {"project": repo_name}, timeout=_LIVENESS_TIMEOUT_SECONDS))
    return projects


def _recent_memory(repo: str, left: int | None) -> str:
    """Return the server-rendered recent memory of `global` and the repo project, fitted to the characters left."""
    args = {"project": repo, "left": left}
    return str(api_client.call("recent-memory", args, timeout=_LIVENESS_TIMEOUT_SECONDS))


def _build_task_start_context(workspace_roots: list[str]) -> list[str]:
    """Build memory-related context notes for task start."""
    parts: list[str] = []
    note = _workspace_entity_note(workspace_roots)
    if note:
        parts.append(note)
    projects = _resolved_project_set(workspace_roots)
    project_list = ", ".join(f"`{project}`" for project in projects)
    parts.append(
        "Session-start guidance: follow the memory rule's Start section. "
        f"Scan for outstanding work across {project_list} only if the opening message asks about outstanding work, "
        "with `search_all_projects(query='task', entityType='task', status=['in-progress','planned'], "
        f"projects={projects})`. Drop the `projects` filter only if the user explicitly asks for the full picture."
    )
    return parts


_LIVENESS_TIMEOUT_SECONDS = 1.0


def _is_memory_server_reachable() -> bool:
    """Return True if a process is accepting connections on the memory server's host:port."""
    return is_server_reachable(_LIVENESS_TIMEOUT_SECONDS)


def _server_runs_heavy_dreams() -> bool:
    """Return True if the memory server runs heavy dreams, False when it does not or cannot be reached."""
    try:
        return bool(api_client.call("dream-heavy", timeout=_LIVENESS_TIMEOUT_SECONDS))
    except api_client.ApiError:
        return False


def _check_block(task_id: str, project_scope: str) -> HookResult | None:
    """Return a block result if the task has exceeded the memory update threshold."""
    if not should_block(task_id):
        return None
    if not _is_memory_server_reachable():
        return HookResult(notes=[_MEMORY_SERVER_DOWN_NOTE.format(url=get_memory_url())])
    return HookResult(block=_MEMORY_BLOCK_TEMPLATE.format(project=project_scope))


def _task_scope(task_id: str, workspace_roots: list[str]) -> str:
    """Return the task's project scope, deriving and persisting it from workspace roots when unset."""
    scope = get_scope(task_id)
    if scope is not None:
        return scope
    for root in workspace_roots:
        detected = _resolve_project(root)
        if detected:
            set_scope(task_id, detected)
            return detected
    return "unknown"


def _parameter_path(tool_name: str, parameters: dict[str, object]) -> str:
    """Return the file or working directory path a tool call carries, or an empty string."""
    if _is_file_edit(tool_name):
        return FileEditParameters.build(parameters).path
    if tool_name in FILE_READ_TOOLS:
        return ReadParameters.build(parameters).path
    if tool_name in SHELL_TOOLS:
        return str(parameters.get("working_dir", "") or parameters.get("cwd", ""))
    return ""


def _record_scope_from_parameters(task_id: str, tool_name: str, parameters: dict[str, object]) -> None:
    """Persist the task's project scope from file paths in tool parameters."""
    path_str = _parameter_path(tool_name, parameters)
    if path_str:
        detected = resolve_project_for_path(path_str)
        if detected:
            set_scope(task_id, detected)


def _foreign_project_note(
    task_id: str, project_scope: str, tool_name: str, parameters: dict[str, object]
) -> HookResult | None:
    """Note, once per task and project, that a tool call's path belongs to another registered project."""
    path_str = _parameter_path(tool_name, parameters)
    detected = resolve_project_for_path(path_str) if path_str else None
    flag = f"{_FOREIGN_PROJECT_FLAG}:{detected}"
    if detected is None or detected == project_scope or has_flag(task_id, flag):
        return None
    mark_flag(task_id, flag, per_session=True)
    return HookResult(notes=[_FOREIGN_PROJECT_NOTE.format(path=path_str, project=detected)])


def _check_memory_scope(
    task_id: str,
    project_scope: str,
    tool_name: str,
    parameters: dict[str, object],
) -> HookResult | None:
    """Block or warn if a memory write targets the wrong project scope."""
    target = _extract_memory_project(tool_name, parameters)
    if target and target != "global" and project_scope not in {"unknown", target}:
        message = _SCOPE_MISMATCH_WARNING.format(
            target=target,
            detected=project_scope,
        )
        if has_scope_blocked(task_id, target):
            return HookResult(notes=[message])
        mark_scope_blocked(task_id, target)
        return HookResult(block=message)
    return None


def _check_memory_write(
    task_id: str,
    project_scope: str,
    tool_name: str,
    parameters: dict[str, object],
) -> HookResult | None:
    """Combine the wrong-scope check with the redundant-date-prefix nudge."""
    result = _check_memory_scope(task_id, project_scope, tool_name, parameters)
    note = _redundant_label_note(tool_name, parameters)
    if note is None:
        return result
    if result is None:
        return HookResult(notes=[note])
    result.notes.append(note)
    return result


def _with_recalled(result: HookResult | None, event: dict[str, object], kind: str) -> HookResult | None:
    """Add the observations that this trigger kind recalls for the event to a hook result as a note."""
    recalled = recall(str(event.get("task_id", "")), event, kind)
    if not recalled:
        return result
    result = result or HookResult()
    result.notes.append(recalled)
    return result


def _str_list(value: object) -> list[str]:
    """Coerce an object to a list of strings."""
    if isinstance(value, list):
        return [str(v) for v in value]
    return []


def _str_dict(value: object) -> dict[str, object]:
    """Coerce an object to a string-keyed dict."""
    if isinstance(value, dict):
        return value
    return {}


ENABLE_PROFANITY_CHECK = False
ENABLE_FRUSTRATION_CHECK = False

_MINCED_OATH = re.compile(
    r"\b(?:"
    r"frick\w*|flippin\w*|friggin\w*|effing|"
    r"darn|dang|heck|drat\w*|doggon\w*|"
    r"dadgum\w*|dagnabbit|dangnabbit|"
    r"gosh|goshdarn\w*|goshdang\w*|golly|goldang\w*|"
    r"criminy|cripes|jeepers|geez|jeez|"
    r"blimey|crikey|strewth|naff|numpty|"
    r"sheesh|"
    r"gadzooks|egad|tarnation"
    r")\b",
    re.IGNORECASE,
)

# Set of strings that should not trigger the profanity hook
SWEAR_EXCLUSIONS = {
    "kill",
}

_SHOUT_CAPS_WORD = re.compile(r"\b[A-Z]{2,}\b")
_SHOUT_MIN_ALPHA = 10
_SHOUT_UPPER_RATIO = 0.7
_SHOUT_MIN_WORD_LEN = 2
_SHOUT_MIN_CAPS_WORDS = 2
_SHOUT_TRAILING_PUNCT = "?!.,"
_SHOUT_REPEAT_PUNCT = re.compile(r"[?!]{2,}")


def _has_repeated_punct(message: str) -> bool:
    """Return True if the message contains a run of repeated `?`/`!`."""
    return bool(_SHOUT_REPEAT_PUNCT.search(message))


def _is_caps_shouting(message: str) -> bool:
    """Return True if the message reads as sustained caps shouting.

    A short acronym or code identifier embedded in mixed-case text must not
    trigger it: shouting means a high uppercase ratio over a substantial run of
    letters, several all-caps words together, or the whole message being one bare
    all-caps word (e.g. `WHAT`), distinct from an acronym embedded in normal text.
    """
    stripped = message.strip().rstrip(_SHOUT_TRAILING_PUNCT).strip()
    if len(stripped) >= _SHOUT_MIN_WORD_LEN and stripped.isalpha() and stripped.isupper():
        return True
    letters = [char for char in message if char.isalpha()]
    if len(letters) >= _SHOUT_MIN_ALPHA:
        upper = sum(1 for char in letters if char.isupper())
        if upper / len(letters) > _SHOUT_UPPER_RATIO:
            return True
    return len(_SHOUT_CAPS_WORD.findall(message)) >= _SHOUT_MIN_CAPS_WORDS


def _record_memory_write(task_id: str, scope: str, tool_name: str, parameters: dict[str, object]) -> None:
    """Reset the reminder counter after a successful memory write, flagging a task write."""
    if _writes_task(scope, tool_name, parameters):
        mark_flag(task_id, _WROTE_TASK, per_session=True)
    reset(task_id)
    record_write()


def _frustration_tier(weight: int) -> tuple[str, int]:
    """Return the (severity label, instructed vote magnitude) for a signal weight."""
    for threshold, severity, vote in _FRUSTRATION_TIERS:
        if weight >= threshold:
            return severity, vote
    _, severity, vote = _FRUSTRATION_TIERS[-1]
    return severity, vote


def _contains_profanity(message: str) -> bool:
    """Return True if the message contains real profanity (lazy-imported classifier)."""
    if not ENABLE_PROFANITY_CHECK:
        return False

    from better_profanity import profanity  # ruff: ignore[import-outside-top-level]

    if not profanity.CENSOR_WORDSET:
        profanity.load_censor_words(whitelist_words=SWEAR_EXCLUSIONS)

    return bool(profanity.contains_profanity(message))


# (detector, label, weight); every detector runs so the note can name all that fire.
_FRUSTRATION_SIGNALS: tuple[tuple[Callable[[str], object], str, int], ...] = (
    (_contains_profanity, "profanity", 2),
    (_is_caps_shouting, "all-caps shouting", 2),
    (_has_repeated_punct, "repeated punctuation", 1),
    (_MINCED_OATH.search, "a minced oath", 1),
)


class MemorySpec:
    """Extension points that MemoryPlugin publishes to other plugins."""

    @hookspec
    def memory_workspace_markers(self) -> frozenset[str]:
        """Return directory names that mark a multi-package workspace root.

        Returns:
            Names of directories whose presence above a repository root makes that directory the workspace anchor.
        """
        raise NotImplementedError


class MemoryPlugin(HooksPlugin):
    """Plugin that provides memory tracking for the hook system."""

    hookspecs = MemorySpec

    def __init__(self) -> None:
        self._handlers: dict[str, Callable[..., HookResult | None]] = {
            "TaskStart": self._on_task_start,
            "TaskCancel": self._on_task_end,
            "TaskComplete": self._on_task_end,
            "TaskResume": self._on_task_resume,
            "PreToolUse": self._on_pre_tool_use,
            "PreMcpToolUse": self._on_pre_mcp_tool_use,
            "PostToolUse": self._on_post_tool_use,
            "UserPromptSubmit": self._on_user_prompt_submit,
            "AttemptCompletion": lambda **_: _counted_nudge(NudgeKind.COMPLETION, _MEMORY_COMPLETION_REMINDER),
            "Stop": self._on_stop,
            "PreCompact": lambda **_: _counted_nudge(NudgeKind.COMPACT, _MEMORY_COMPACT_WARNING),
        }

    @hookimpl(optionalhook=True)
    def startup_blocks(self, workspace_roots: list[str]) -> list[StartupBlock]:
        """Return the recent-memory block for the workspace's project, or none without a workspace."""
        repo = (_resolve_project(workspace_roots[0]) or Path(workspace_roots[0]).name) if workspace_roots else ""
        if not repo:
            return []
        return [
            StartupBlock(
                title="recent memory",
                replaces=(
                    f"call read_graph on `global` and `{repo}` and get_entity_with_relations on `project/{repo}`"
                ),
                body=lambda left: _recent_memory(repo, left),
                order=20,
            )
        ]

    def on_hook(self, hook_name: str, **kwargs: object) -> HookResult | None:
        """Handle hook events for memory tracking."""
        handler = self._handlers.get(hook_name)
        if handler is None:
            return None
        return handler(**kwargs)

    def _on_task_start(self, **kwargs: object) -> HookResult:
        task_id = str(kwargs.get("task_id", ""))
        workspace_roots = _str_list(kwargs.get("workspace_roots", []))
        clear(task_id)
        auto_note = self._maybe_auto_register(workspace_roots)
        if workspace_roots:
            set_scope(task_id, _resolve_project(workspace_roots[0]) or Path(workspace_roots[0]).name)
        notes = _build_task_start_context(workspace_roots)
        if auto_note:
            notes.append(auto_note)
        return HookResult(notes=notes)

    def _maybe_auto_register(self, workspace_roots: list[str]) -> str | None:
        """Self-heal the workspace-to-project mapping, returning a note or None.

        Best-effort and non-destructive: registers the workspace only when its project
        can be identified safely (see _safe_project) and never overwrites an existing
        mapping or the home directory. A server failure is swallowed so task start is
        never broken. Returns None when a path is registered silently or nothing is done,
        and a guidance note when the workspace maps to no identifiable project.
        """
        target = _registration_target(workspace_roots)
        if target is None:
            return None
        anchor, basename = target
        try:
            args = {"anchor": str(anchor), "basename": basename}
            project = api_client.call("register-workspace", args, timeout=_LIVENESS_TIMEOUT_SECONDS)
        except api_client.ApiError:
            return None
        if project is None:
            return _AUTO_REGISTER_UNKNOWN_NOTE.format(anchor=anchor)
        return _AUTO_REGISTERED_NOTE.format(project=project, anchor=anchor)

    def _on_stop(self, **kwargs: object) -> HookResult | None:
        self._capture_turn(**kwargs)
        return _with_recalled(self._gate_stop(**kwargs), kwargs, "mention")

    def _capture_turn(self, **kwargs: object) -> None:
        """Queue the finished turn's prompt and reply on the server, when capture is on."""
        task_id = str(kwargs.get("task_id", ""))
        prompt = take_prompt(task_id).strip()
        transcript_path = kwargs.get("transcript_path")
        if (
            not prompt
            or os.environ.get(DREAM_SESSION_ENV)
            or not isinstance(transcript_path, str)
            or _is_exempt_agent(str(kwargs.get("agent_type", "")))
            or is_subagent(kwargs)
        ):
            return
        reply = get_protocol().transcript.turn_assistant_text(transcript_path).strip()
        if reply:
            args = {
                "project": _task_scope(task_id, _str_list(kwargs.get("workspace_roots", []))),
                "prompt": prompt,
                "reply": reply,
            }
            with contextlib.suppress(api_client.ApiError):
                api_client.call("capture-turn", args, timeout=_LIVENESS_TIMEOUT_SECONDS)

    def _gate_stop(self, **kwargs: object) -> HookResult | None:
        """Block finishing wide work once per user prompt, or per stop where no prompt hook runs, without a `task/`."""
        task_id = str(kwargs.get("task_id", ""))
        if (
            _is_exempt_agent(str(kwargs.get("agent_type", "")))
            or is_subagent(kwargs)
            or not has_flag(task_id, _WIDE_WORK)
            or any(has_flag(task_id, name) for name in (_WROTE_TASK, _STOP_BLOCKED))
            or not _is_memory_server_reachable()
        ):
            if CanonicalHook.USER_PROMPT_SUBMIT not in get_protocol().supported_hooks:
                reset_work(task_id, (_WIDE_WORK, _WROTE_TASK, _STOP_BLOCKED))
            return None
        mark_flag(task_id, _STOP_BLOCKED)
        return HookResult(block=_TASKS_REQUIRED_BLOCK)

    def _on_task_end(self, **kwargs: object) -> None:
        clear(str(kwargs.get("task_id", "")))

    def _on_task_resume(self, **kwargs: object) -> HookResult | None:
        workspace_roots = _str_list(kwargs.get("workspace_roots", []))
        note = _workspace_entity_note(workspace_roots)
        return HookResult(notes=[note]) if note else None

    def _on_user_prompt_submit(self, **kwargs: object) -> HookResult | None:
        """Start new work on a real message, name memories matching it, and nudge on a review backlog or frustration."""
        task_id = str(kwargs.get("task_id", ""))
        message = str(kwargs.get("message", ""))
        if message.strip():
            reset_work(task_id, (_WIDE_WORK, _WROTE_TASK, _STOP_BLOCKED))
            if load_settings().capture_enabled:
                stash_prompt(task_id, message)
        notes: list[str] = []
        scope = _task_scope(task_id, _str_list(kwargs.get("workspace_roots", [])))
        surfaced = surface(task_id, message, [scope, "global"])
        if surfaced:
            notes.append(surfaced)
        if should_nudge() and not _server_runs_heavy_dreams():
            reset_review()
            nudge_count.record(NudgeKind.REVIEW)
            notes.append(_HEAVY_DREAM_NUDGE)
        frustration_note = self._frustration_note(message)
        if frustration_note:
            notes.append(frustration_note)
        return HookResult(notes=notes) if notes else None

    def _frustration_note(self, message: str) -> str | None:
        """Return a tier-scaled frustration nudge, or None when no signal fires."""
        if not ENABLE_FRUSTRATION_CHECK:
            return None
        hits = [(label, w) for detect, label, w in _FRUSTRATION_SIGNALS if detect(message)]
        if not hits:
            return None
        severity, vote = _frustration_tier(sum(w for _, w in hits))
        return _FRUSTRATION_NUDGE_TEMPLATE.format(
            severity=severity, signals=" + ".join(label for label, _ in hits), vote=vote
        )

    def _on_pre_tool_use(self, **kwargs: object) -> HookResult | None:
        tick_turn(str(kwargs.get("task_id", "")))
        recalled = recall(str(kwargs.get("task_id", "")), kwargs, "pattern")
        if recalled:
            return HookResult(block=recalled)
        return _with_recalled(self._gate_tool_use(**kwargs), kwargs, "change")

    def _gate_tool_use(self, **kwargs: object) -> HookResult | None:
        tool_name = str(kwargs.get("tool_name", ""))
        parameters = _str_dict(kwargs.get("parameters", {}))
        if _blocks_subagent_write(kwargs, _is_memory_write(tool_name, parameters)):
            return HookResult(block=_SUBAGENT_WRITE_BLOCK)
        agent_type = str(kwargs.get("agent_type", ""))
        if _is_exempt_agent(agent_type):
            return None
        task_id = str(kwargs.get("task_id", ""))
        project_scope = _task_scope(task_id, _str_list(kwargs.get("workspace_roots", [])))
        if _is_memory_write(tool_name, parameters):
            return _check_memory_write(task_id, project_scope, tool_name, parameters)
        if _is_memory_read(tool_name, parameters) or _is_uncounted_call(tool_name, parameters, kwargs):
            return None
        if is_subagent(kwargs):
            return None
        return _check_block(task_id, project_scope) or _foreign_project_note(
            task_id, project_scope, tool_name, parameters
        )

    def _on_pre_mcp_tool_use(self, **kwargs: object) -> HookResult | None:
        result = self._gate_mcp_tool_use(**kwargs)
        if str(kwargs.get("mcp_tool_name", "")) not in DEDUPED_READ_TOOLS or (result is not None and result.block):
            return result
        task_id = str(kwargs.get("task_id", ""))
        result = result or HookResult()
        result.updated_input = {
            **_str_dict(kwargs.get("mcp_arguments")),
            "context_window_id": get_window(task_id),
            "context_turn": tick_turn(task_id, 0),
        }
        return result

    def _gate_mcp_tool_use(self, **kwargs: object) -> HookResult | None:
        mcp_tool_name = str(kwargs.get("mcp_tool_name", ""))
        if _blocks_subagent_write(kwargs, mcp_tool_name in _MEMORY_WRITE_TOOL_NAMES):
            return HookResult(block=_SUBAGENT_WRITE_BLOCK)
        agent_type = str(kwargs.get("agent_type", ""))
        if _is_exempt_agent(agent_type):
            return None
        task_id = str(kwargs.get("task_id", ""))
        project_scope = _task_scope(task_id, _str_list(kwargs.get("workspace_roots", [])))
        if mcp_tool_name in _MEMORY_WRITE_TOOL_NAMES:
            mcp_arguments = kwargs.get("mcp_arguments", "{}")
            params: dict[str, object] = {
                "tool_name": mcp_tool_name,
                "arguments": mcp_arguments,
            }
            return _check_memory_write(task_id, project_scope, "use_mcp_tool", params)
        if mcp_tool_name in _MEMORY_READ_TOOL_NAMES or kwargs.get("parent_tool_call_id"):
            return None
        if is_subagent(kwargs):
            return None
        return _check_block(task_id, project_scope)

    def _on_post_tool_use(self, **kwargs: object) -> HookResult | None:
        return _with_recalled(self._count_tool_use(**kwargs), kwargs, "path")

    def _count_tool_use(self, **kwargs: object) -> HookResult | None:
        agent_type = str(kwargs.get("agent_type", ""))
        if _is_exempt_agent(agent_type) or is_subagent(kwargs):
            return None
        task_id = str(kwargs.get("task_id", ""))
        tool_name = str(kwargs.get("tool_name", ""))
        parameters = _str_dict(kwargs.get("parameters", {}))
        workspace_roots = _str_list(kwargs.get("workspace_roots", []))
        _task_scope(task_id, workspace_roots)

        if _is_file_edit(tool_name):
            mark_edited(task_id)
        if _is_wide_work(task_id, tool_name, parameters):
            mark_flag(task_id, _WIDE_WORK, per_session=True)

        if _is_memory_write(tool_name, parameters):
            if not _is_error_result(kwargs.get("tool_result")):
                _record_memory_write(task_id, _task_scope(task_id, workspace_roots), tool_name, parameters)
            return None

        if (
            _is_memory_read(tool_name, parameters)
            or _is_bookkeeping_tool(tool_name)
            or _is_uncounted_call(tool_name, parameters, kwargs)
        ):
            return None

        if _is_file_edit(tool_name):
            increment(task_id, _EDIT_TOOL_WEIGHT)
        elif has_edited(task_id):
            increment(task_id)
        _record_scope_from_parameters(task_id, tool_name, parameters)

        if should_warn(task_id):
            reminder = _MEMORY_REMINDER_TEMPLATE.format(
                project=_task_scope(task_id, workspace_roots),
            )
            return _counted_nudge(NudgeKind.REMINDER, reminder)

        return None
