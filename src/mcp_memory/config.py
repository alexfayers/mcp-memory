"""Shared configuration for the mcp-memory package."""

from __future__ import annotations

from enum import StrEnum
import importlib
import json
import os
from pathlib import Path
import re
import socket
import tomllib
from typing import TYPE_CHECKING, Annotated, Any
from urllib.parse import urlparse

from pydantic import Field, TypeAdapter, ValidationError, field_validator
from pydantic_settings import (
    BaseSettings,
    EnvSettingsSource,
    NoDecode,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    TomlConfigSettingsSource,
)

from .path_migration import migrate
from .tool_paths import old_tool_dir, tool_dir

if TYPE_CHECKING:
    from pydantic.fields import FieldInfo

_TOOL = "mcp-memory"
_DB_NAME = "memory.db"
_CONFIG_NAME = "config.toml"
_ENV_PREFIX = "MCP_MEMORY_"
_ENV_SETTINGS = frozenset({"db_path", "port", "url", "backup_enabled", "workspace_markers"})
_DEFAULT_PORT = "8000"
_DEFAULT_DREAM_MODEL = "claude-sonnet-5-5"
_DEFAULT_DREAM_HEAVY_MODEL = "claude-opus-5-5"
_DREAM_AGENT_NAME = "dream-agent"
LOG_NAME = "mcp-memory.log"


class StateFile(StrEnum):
    """Every state file the modules write. `migrate_paths` copies each one."""

    ACTIVITY = "last-activity.json"
    DREAM_STATUS = "dream-status.json"
    RECALL_PATCH_IDS = "recall-patch-ids.json"
    RECALL_TRIGGERS = "recall-triggers.json"
    HEAVY_DREAM = "heavy-dream-state.json"
    TRACKER = "memory-tracker-state.json"
    TRACKER_CONTEXT = "memory-tracker-context.json"
    NUDGES = "memory-nudges.json"
    EVAL_TELEMETRY = "eval-telemetry.json"


OLD_HEAVY_DREAM_STATE = "memory-review-state.json"
_STATE_FILES = (*StateFile, LOG_NAME, OLD_HEAVY_DREAM_STATE)


def get_config_path() -> Path:
    """Return the mcp-memory config file."""
    return tool_dir(_TOOL, "config") / _CONFIG_NAME


class _KeptEnvSource(EnvSettingsSource):
    """Read from the environment only the settings that scripts and the installed service set."""

    def get_field_value(self, field: FieldInfo, field_name: str) -> tuple[Any, str, bool]:
        if field_name not in _ENV_SETTINGS:
            return None, field_name, False
        return super().get_field_value(field, field_name)


class Settings(BaseSettings):
    """The mcp-memory settings, read from the environment, then the config file, then the defaults.

    Only ``db_path``, ``port``, ``url``, ``backup_enabled`` and ``workspace_markers`` (comma-separated) are read
    from the environment, as ``MCP_MEMORY_<NAME>``.
    """

    model_config = SettingsConfigDict(env_prefix=_ENV_PREFIX, extra="ignore")

    db_path: Path | None = Field(default=None, description="Database file. Unset uses the default path")
    port: int | None = Field(default=None, description="HTTP port. Unset uses the installed service's port, then 8000")
    url: str | None = Field(
        default=None,
        description="URL that dream passes, the hook plugin and the CLI use to reach the server. Overrides port",
    )
    no_service: bool = Field(
        default=False, description="Make setup-service and install leave launchd and systemd alone"
    )
    max_observation_chars: int = Field(
        default=2000,
        description="Per-entity observation character budget for reads, highest-voted first. Negative means"
        " unlimited. 0 keeps only the highest-voted observation",
    )
    dedupe_turns: int = Field(
        default=40,
        description="Tool calls for which a read shows observations it already returned as hashes. 0 disables",
    )
    strict_policy: bool = Field(
        default=False, description="Reject project-scoped user-preferences and direct task -> project relations"
    )
    sweep_interval_seconds: float = Field(default=43200, description="How often the maintenance sweep runs")
    archive_enabled: bool = Field(
        default=True, description="Sweep: archive resolved entities left untouched for a long time"
    )
    gc_enabled: bool = Field(default=False, description="Sweep: soft-delete strongly downvoted orphan entities")
    purge_enabled: bool = Field(
        default=False, description="Sweep: permanently delete items soft-deleted before the grace window"
    )
    purge_grace_days: int = Field(default=30, description="Grace window for the purge")
    call_metrics_enabled: bool = Field(default=True, description="Record per-call usage metrics")
    call_metrics_retention_days: int = Field(default=90, description="Days to keep call metrics")
    surfaced_retention_days: int = Field(
        default=-1, description="Days to keep retrieval telemetry. Negative means forever. The ranking eval needs it"
    )
    eval_cache_ttl_seconds: int = Field(default=300, description="How long a computed ranking-quality report is cached")
    backup_enabled: bool = Field(
        default=True, description="Back up the database on start, every interval and before each heavy dream pass"
    )
    backup_dir: Path | None = Field(
        default=None, description="Directory holding database backups. Unset uses backups beside the database"
    )
    backup_interval_seconds: float = Field(default=21600, description="How often the server backs up the database")
    backup_keep_daily: int = Field(default=7, description="Days that keep their newest backup")
    backup_keep_weekly: int = Field(default=4, description="ISO weeks that keep their newest backup")
    backup_keep_monthly: int = Field(default=6, description="Months that keep their newest backup")
    auto_vote_window_seconds: float = Field(
        default=1800, description="How soon after a search an edit counts as an automatic +1"
    )
    auto_vote_max_per_day: int = Field(default=3, description="Per-entity daily cap on automatic votes")
    workspace_markers: Annotated[list[str], NoDecode] = Field(
        default=[],
        description="Directory names that mark a multi-package workspace root, so sibling packages share one project",
    )
    readonly_agents: list[str] = Field(default=[], description="Extra agent types exempt from the memory-update gate")
    edit_tools: list[str] = Field(
        default=[], description="Extra file-edit tool names, counted at reduced weight toward the gate"
    )
    wrapper_tools: list[str] = Field(
        default=[], description="Extra tools that run other tool calls, counted as one call"
    )
    uncounted_tools: list[str] = Field(default=[], description="Extra bookkeeping tools not counted toward the gate")
    allow_subagent_writes: bool = Field(default=False, description="Let subagents and teammates write memory")
    dream_enabled: bool = Field(default=False, description="Enable the light dream tier")
    dream_idle_seconds: float = Field(default=1800, description="Idle time before the light pass fires")
    dream_poll_seconds: float = Field(default=300, description="How often to check whether the light pass is due")
    dream_model: str | None = Field(
        default=None, description="Claude model id for the light tier. Applies to claude -p only"
    )
    dream_timeout: float = Field(default=300, description="Timeout per light pass, seconds")
    dream_max_votes: int = Field(
        default=15, description="Advisory cap on entities and observations demoted per light pass"
    )
    dream_heavy_enabled: bool = Field(
        default=False, description="Enable the heavy dream tier and turn off the heavy-dream nudge"
    )
    dream_heavy_idle_seconds: float = Field(default=5400, description="Idle time before the heavy pass fires")
    dream_heavy_poll_seconds: float = Field(default=900, description="How often to check whether the heavy pass is due")
    dream_heavy_model: str | None = Field(
        default=None, description="Claude model id for the heavy tier. Applies to claude -p only"
    )
    dream_heavy_timeout: float = Field(default=600, description="Timeout per heavy pass, seconds")
    dream_heavy_max_ops: int = Field(default=10, description="Advisory cap on structural changes per heavy pass")
    dream_pi_model_light: str | None = Field(default=None, description="Pi model for the light tier, as provider/id")
    dream_pi_model_heavy: str | None = Field(default=None, description="Pi model for the heavy tier, as provider/id")
    dream_pi_extensions: list[str] = Field(
        default=[], description="Pi extension paths to load, for a model provider that an extension supplies"
    )
    dream_agent_dir: Path | None = Field(
        default=None, description="The pi dream agent directory. Unset uses the default path"
    )

    @field_validator("workspace_markers", mode="before")
    @classmethod
    def _split_comma_separated(cls, value: object) -> object:
        return [part.strip() for part in value.split(",") if part.strip()] if isinstance(value, str) else value

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,  # ruff: ignore[unused-class-method-argument]
        dotenv_settings: PydanticBaseSettingsSource,  # ruff: ignore[unused-class-method-argument]
        file_secret_settings: PydanticBaseSettingsSource,  # ruff: ignore[unused-class-method-argument]
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return init_settings, _KeptEnvSource(settings_cls), TomlConfigSettingsSource(settings_cls, get_config_path())


def settings_export() -> dict[str, Any]:
    """Return the config file path and the settings JSON schema, for ``llm-prompts settings``."""
    return {"config_file": str(get_config_path().absolute()), "schema": Settings.model_json_schema()}


def load_settings() -> Settings:
    """Return the settings as they are now, so a change to the file or the environment applies at once."""
    return Settings()


def _file_only_setting(env_name: str) -> str | None:
    """Return the setting a removed ``MCP_MEMORY_<NAME>`` or ``MCP_<NAME>`` variable named, if any."""
    file_only = Settings.model_fields.keys() - _ENV_SETTINGS
    for prefix in (_ENV_PREFIX, "MCP_"):
        if env_name.startswith(prefix) and (name := env_name[len(prefix) :].lower()) in file_only:
            return name
    return None


def unread_env_names() -> list[str]:
    """Return the set environment variables that name a setting now read only from the config file."""
    return sorted(name for name in os.environ if _file_only_setting(name))


def adopt_env_settings(env: dict[str, str]) -> list[str]:
    """Append the settings that removed variables in ``env`` set to the config file, unless the file sets them.

    A comma-separated value becomes a list for a list setting. A value that is not valid is left out.

    Returns:
        The names of the variables written to the file.
    """
    path = get_config_path()
    present = tomllib.loads(path.read_text(encoding="utf-8")).keys() if path.exists() else set()
    adopted, lines = [], []
    for env_name, raw in sorted(env.items()):
        name = _file_only_setting(env_name)
        if name is None or name in present:
            continue
        field = Settings.model_fields[name]
        value: object = (
            [part.strip() for part in raw.split(",") if part.strip()] if field.annotation == list[str] else raw
        )
        try:
            parsed = TypeAdapter[object](field.annotation or str).validate_python(value)
        except ValidationError:
            continue
        adopted.append(env_name)
        lines.append(f"{name} = {json.dumps(str(parsed) if isinstance(parsed, Path) else parsed)}\n")
    if lines:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as file:
            file.writelines(lines)
    return adopted


_LAUNCHD_LABEL = "com.mcp-memory"
_LAUNCHD_PLIST = Path.home() / "Library" / "LaunchAgents" / f"{_LAUNCHD_LABEL}.plist"
_SYSTEMD_UNIT = Path("/etc/systemd/system/mcp-memory.service")
_PLIST_PORT_RE = re.compile(r"<key>MCP_MEMORY_PORT</key>\s*<string>(\d+)</string>")


def detect_service_port() -> str | None:
    """Return the port of an installed mcp-memory service, or None if none is installed."""
    if _LAUNCHD_PLIST.exists():
        match = _PLIST_PORT_RE.search(_LAUNCHD_PLIST.read_text(encoding="utf-8"))
        if match:
            return match.group(1)
    if _SYSTEMD_UNIT.exists():
        for line in _SYSTEMD_UNIT.read_text(encoding="utf-8").splitlines():
            if line.startswith("Environment=MCP_MEMORY_PORT="):
                return line.split("=", 2)[2]
    return None


def get_default_db_path() -> Path:
    """Return the built-in default database path in the data folder, ignoring any override."""
    return tool_dir(_TOOL, "data") / _DB_NAME


def get_old_default_db_path() -> Path:
    """Return the default database path in the shared llm-prompts root, used before the XDG folders."""
    return old_tool_dir(_TOOL, "data") / _DB_NAME


def get_db_path() -> Path:
    """Return the configured database path, else the default path, else the old default path while only it exists.

    Only `mcp-memory utils migrate-db` moves the database from the old default path.
    """
    if explicit := load_settings().db_path:
        return explicit.expanduser()
    return _new_or_old(get_default_db_path(), get_old_default_db_path())


def get_data_dir() -> Path:
    """Return the directory containing the database file."""
    return get_db_path().parent


def _new_or_old(new: Path, old: Path) -> Path:
    """Return ``old`` while only it exists, else ``new``."""
    return old if old.exists() and not new.exists() else new


def get_state_dir() -> Path:
    """Return the folder holding the state files and the server log."""
    return tool_dir(_TOOL, "state")


def get_state_path(name: str) -> Path:
    """Return the state file ``name`` in the state folder, else beside the database while only that one exists."""
    return _new_or_old(get_state_dir() / name, get_data_dir() / name)


def _old_dream_agent_dir() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or "~/.config").expanduser() / _TOOL / _DREAM_AGENT_NAME


def get_dream_agent_dir() -> Path:
    """Return the persistent pi agent directory that dream spawns run in, created on demand.

    The configured directory, else ``dream-agent`` in the config folder, else the old
    ``mcp-memory/dream-agent`` under XDG_CONFIG_HOME while only that one exists.
    """
    if explicit := load_settings().dream_agent_dir:
        return explicit.expanduser()
    return _new_or_old(tool_dir(_TOOL, "config") / _DREAM_AGENT_NAME, _old_dream_agent_dir())


def migrate_paths() -> dict[str, str]:
    """Copy the state files and the dream agent directory from their old paths into their folders.

    The old files stay in place. The pi files that the dream agent directory links to are left out,
    so the server links them again.

    Returns:
        The reason for each folder that was not copied, keyed by kind.
    """
    old_data, old_agent = get_data_dir(), _old_dream_agent_dir()
    new_agent = tool_dir(_TOOL, "config") / _DREAM_AGENT_NAME
    copies = [(old_data / name, get_state_dir() / name) for name in _STATE_FILES]
    if old_agent.is_dir():
        copies += [(child, new_agent / child.name) for child in sorted(old_agent.iterdir()) if not child.is_symlink()]
    return migrate({"state": get_state_dir(), "config": tool_dir(_TOOL, "config")}, copies)


def get_workspace_markers() -> tuple[str, ...]:
    """Return the directory names that mark a multi-package workspace root.

    Empty by default so the feature stays opt-in and build-system-agnostic. When a marker
    directory is found above a package's own repository root, that outer directory is treated
    as the workspace root so sibling packages share one project scope.
    """
    return tuple(marker.strip() for marker in load_settings().workspace_markers if marker.strip())


def resolve_port() -> str:
    """Return the configured port, then the port of an installed service, then the default port."""
    port = load_settings().port
    return str(port) if port is not None else detect_service_port() or _DEFAULT_PORT


def get_memory_url() -> str:
    """Return the mcp-memory server URL that dream spawns, the hooks and the CLI connect to."""
    return load_settings().url or f"http://localhost:{resolve_port()}/mcp"


def is_server_reachable(timeout: float) -> bool:
    """Return whether a process accepts connections on the memory URL's host and port."""
    parsed = urlparse(get_memory_url())
    try:
        socket.create_connection((parsed.hostname or "localhost", parsed.port or 80), timeout=timeout).close()
    except OSError:
        return False
    return True


def api_base() -> str:
    """Return the server's base URL for its HTTP API: the memory URL without its trailing ``/mcp``."""
    return get_memory_url().rstrip("/").removesuffix("/mcp")


def get_auto_vote_window_seconds() -> float:
    """Return how long after a search an edit still counts as an implicit-usefulness vote.

    The deterministic auto-vote fires only when a surfaced entity is edited within this
    window; longer windows attribute more edits to a search, shorter ones are stricter.
    """
    return load_settings().auto_vote_window_seconds


def get_auto_vote_max_per_day() -> int:
    """Return the per-entity daily cap on deterministic auto-votes, bounding score growth."""
    return load_settings().auto_vote_max_per_day


def get_dream_enabled() -> bool:
    """Return whether the autonomous dream curation pass runs (opt-in, off by default)."""
    return load_settings().dream_enabled


def get_dream_idle_seconds() -> float:
    """Return the genuine-idle window before the light dream pass fires (once per session)."""
    return load_settings().dream_idle_seconds


def get_dream_poll_seconds() -> float:
    """Return how often the idle-watcher checks whether a dream pass is due."""
    return load_settings().dream_poll_seconds


def _resolve_model(name: str) -> str:
    """Return the id this Claude Code install requests for a model name, else the name."""
    try:
        claude_models = importlib.import_module("llm_prompts.claude_models")
    except ImportError:
        return name
    return str(claude_models.resolve_model(name))


def get_dream_model() -> str:
    """Return the model id used for dream spawns."""
    return load_settings().dream_model or _resolve_model(_DEFAULT_DREAM_MODEL)


def get_dream_pi_model(*, heavy: bool) -> str | None:
    """Return the configured pi model for a dream tier, or None to fall back to the agent settings.

    A ``provider/id`` pattern pi accepts.
    """
    settings = load_settings()
    return (settings.dream_pi_model_heavy if heavy else settings.dream_pi_model_light) or None


def get_dream_pi_extensions() -> tuple[str, ...]:
    """Return the extension paths a dream pi spawn loads, e.g. the package providing the model's provider.

    Empty by default. Pi runs with extension discovery off, so a provider that comes from an
    extension must be listed here.
    """
    return tuple(str(Path(path.strip()).expanduser()) for path in load_settings().dream_pi_extensions if path.strip())


def get_pi_agent_dir() -> Path:
    """Return the user's own pi agent directory: PI_CODING_AGENT_DIR, else ``~/.pi/agent``."""
    return Path(os.environ.get("PI_CODING_AGENT_DIR") or "~/.pi/agent").expanduser()


def get_dream_timeout() -> float:
    """Return the overall timeout for a single dream spawn."""
    return load_settings().dream_timeout


def get_dream_max_votes() -> int:
    """Return the advisory cap on how many entities a single dream pass may demote."""
    return load_settings().dream_max_votes


def get_dream_heavy_enabled() -> bool:
    """Return whether the heavy structural dream tier runs (opt-in, off by default).

    Independent of the light tier - the heavy tier merges duplicates and downvotes,
    so it is enabled separately and defaults off.
    """
    return load_settings().dream_heavy_enabled


def get_dream_heavy_idle_seconds() -> float:
    """Return the genuine-idle window before the heavy dream pass fires (once per session).

    Measured from the true start of the idle session; the heavy tier fires once
    when the session's genuine idle reaches this threshold. Larger than the light
    threshold so the heavy pass covers the whole quiet period.
    """
    return load_settings().dream_heavy_idle_seconds


def get_dream_heavy_poll_seconds() -> float:
    """Return how often the heavy-tier watcher checks whether a pass is due."""
    return load_settings().dream_heavy_poll_seconds


def get_dream_heavy_model() -> str:
    """Return the model id for heavy dream spawns, defaulting to Opus.

    Structural curation (merges) benefits from a stronger model than the light pass.
    """
    return load_settings().dream_heavy_model or _resolve_model(_DEFAULT_DREAM_HEAVY_MODEL)


def get_dream_heavy_timeout() -> float:
    """Return the overall timeout for a single heavy dream spawn."""
    return load_settings().dream_heavy_timeout


def get_dream_heavy_max_ops() -> int:
    """Return the advisory cap on how many entities a single heavy pass may merge or demote."""
    return load_settings().dream_heavy_max_ops


def get_purge_enabled() -> bool:
    """Return whether soft-deleted entities, observations and relations are hard-purged past the grace window.

    Off by default so a normal boot (and every test database) never silently
    hard-deletes a soft-deleted row.
    """
    return load_settings().purge_enabled


def get_purge_grace_days() -> int:
    """Return how long a soft-deleted entity is retained before it may be purged."""
    return load_settings().purge_grace_days


def get_surfaced_retention_days() -> int:
    """Return how long surfaced_entities retrieval telemetry is retained before pruning.

    Negative values mean unlimited (the default): the used_at labels are the ranking eval's
    only ground truth and cannot be regenerated once deleted.
    """
    return load_settings().surfaced_retention_days


def get_max_observation_chars() -> int:
    """Return the per-entity cumulative observation-content character budget for reads.

    Negative values mean unlimited (full detail). Zero means a literal zero-char budget
    (only the single highest-voted observation is kept). Applied best-first (highest-voted
    observations kept) so large entities stay findable without overflowing the client's context.
    """
    return load_settings().max_observation_chars


def get_dedupe_turns() -> int:
    """Return how many tool calls a sent observation stays deduplicated in a context window; 0 disables."""
    return load_settings().dedupe_turns


def get_call_metrics_enabled() -> bool:
    """Return whether per-call usage metrics (byte sizes + option usage) are recorded."""
    return load_settings().call_metrics_enabled


def get_call_metrics_retention_days() -> int:
    """Return how long tool_calls usage telemetry is retained before pruning."""
    return load_settings().call_metrics_retention_days


def get_sweep_interval_seconds() -> float:
    """Return how often the server's background loop runs the maintenance sweeps."""
    return load_settings().sweep_interval_seconds


def get_backup_enabled() -> bool:
    """Return whether the server backs up the database periodically and before each heavy dream pass."""
    return load_settings().backup_enabled


def get_backup_dir() -> Path:
    """Return the directory holding database backups, defaulting to ``backups`` beside the database."""
    configured = load_settings().backup_dir
    return configured.expanduser() if configured else get_data_dir() / "backups"


def get_backup_interval_seconds() -> float:
    """Return how often the server's background loop backs up the database."""
    return load_settings().backup_interval_seconds


def get_backup_keep_daily() -> int:
    """Return how many days keep their newest backup once past the last 24 hours."""
    return load_settings().backup_keep_daily


def get_backup_keep_weekly() -> int:
    """Return how many ISO weeks keep their newest backup."""
    return load_settings().backup_keep_weekly


def get_backup_keep_monthly() -> int:
    """Return how many months keep their newest backup."""
    return load_settings().backup_keep_monthly


def get_eval_cache_ttl_seconds() -> int:
    """Return how long a computed retrieval-quality EvalReport stays cached."""
    return load_settings().eval_cache_ttl_seconds


def get_archive_enabled() -> bool:
    """Return whether stale resolved entities are auto-archived on startup.

    On by default, unlike the GC/purge sweeps below: leaving it off means nobody would
    ever see the feature. See the archive sweep in the storage maintenance module for the criteria.
    """
    return load_settings().archive_enabled


def get_gc_enabled() -> bool:
    """Return whether downvoted orphan entities are garbage-collected on startup.

    Off by default so a normal boot (and every test database) never reaps an
    entity. Reversible: the GC only soft-deletes, so the grace-window purge stays
    the sole path to permanent removal.
    """
    return load_settings().gc_enabled


def get_strict_policy_enabled() -> bool:
    """Return whether stricter write-time memory policy checks are enforced.

    Off by default so existing local databases continue to work unless the user
    explicitly opts into tighter scope and relation constraints.
    """
    return load_settings().strict_policy


def get_no_service() -> bool:
    """Return whether the CLI leaves launchd and systemd alone."""
    return load_settings().no_service
