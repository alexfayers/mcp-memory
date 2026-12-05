# Configuration

Settings live in `config.toml` in the mcp-memory config folder, `$XDG_CONFIG_HOME/mcp-memory` (default `~/.config/mcp-memory`), as `name = value` lines. The server, the CLI and the hook plugin read the file each time they use a setting. `mcp-memory settings schema` prints the JSON schema of every setting with its default and description. `llm-prompts settings` reads the same schema and the config file path through the `mcp-memory` entry point in the `llm_prompts.settings` group. To find a default, see `Settings` in [config.py](https://github.com/fayers-ai/memory/blob/main/src/mcp_memory/config.py). Some limits are fixed in code: the archive age (`ARCHIVE_STALE_DAYS`) and the planned task review age (`PLANNED_REVIEW_DAYS`) in [ranking.py](https://github.com/fayers-ai/memory/blob/main/src/mcp_memory/storage/pure/ranking.py)) and the GC vote floor (`GC_DOWNVOTE_FLOOR` in [maintenance.py](https://github.com/fayers-ai/memory/blob/main/src/mcp_memory/storage/operations/maintenance.py)).

```toml
dream_enabled = true
backup_keep_daily = 14
workspace_markers = [".workspace-root"]
```

These settings also read an environment variable, which wins over the file:

| Setting | Variable |
|---|---|
| `db_path` | `MCP_MEMORY_DB_PATH` |
| `port` | `MCP_MEMORY_PORT` |
| `url` | `MCP_MEMORY_URL` |
| `backup_enabled` | `MCP_MEMORY_BACKUP_ENABLED` |
| `workspace_markers` | `MCP_MEMORY_WORKSPACE_MARKERS`, comma-separated |

The server logs a warning for any other `MCP_MEMORY_*`, `MCP_DREAM_*` or `MCP_AUTO_VOTE_*` variable that names a setting. `mcp-memory setup-service` and `mcp-memory install` write those settings from your shell and the installed service to the config file, unless the file already sets them. The service gets only `MCP_MEMORY_DB_PATH`, `MCP_MEMORY_PORT`, `PATH`, `DO_NOT_TRACK` and `LLM_PROMPTS_NO_TELEMETRY`. An unset `DO_NOT_TRACK` or `LLM_PROMPTS_NO_TELEMETRY` keeps the installed value.

State files and the server log are in `$XDG_STATE_HOME/mcp-memory` (default `~/.local/state/mcp-memory`). The server copies them there from beside the database on start and keeps the old files. Until then, the old files stay in use.

## Server

| Setting | Description |
|---|---|
| `db_path` | Database file |
| `port` | HTTP port |
| `url` | URL that dream passes, the hook plugin and the CLI use to reach the server. Overrides `port` and the installed service's port |
| `no_service` | When true, `setup-service` and `install` leave launchd and systemd alone. They install no service and remove no retired one |
| `max_observation_chars` | Per-entity observation character budget for reads, highest-voted first. Negative means unlimited. `0` keeps only the highest-voted observation and notes that the rest were left out |
| `dedupe_turns` | Tool calls for which a read shows observations it already returned in the same context window as hashes in `seen`. `0` disables |
| `strict_policy` | Reject project-scoped `user-preferences` and direct `task -> project` relations |
| `sweep_interval_seconds` | How often the maintenance sweep runs. It also runs once at startup |
| `archive_enabled` | Sweep: archive resolved entities left untouched for a long time, unless they were surfaced and then acted on. It never archives a planned `task/` |
| `gc_enabled` | Sweep: soft-delete strongly downvoted orphan entities with no live incoming relation |
| `purge_enabled` | Sweep: permanently delete items soft-deleted before the grace window. Nothing else removes them for good |
| `purge_grace_days` | Grace window for the purge |
| `call_metrics_enabled` | Record per-call usage metrics (byte sizes and option usage) |
| `call_metrics_retention_days` | Days to keep call metrics |
| `surfaced_retention_days` | Days to keep retrieval telemetry. Negative means forever. It keeps a used row of a live, unarchived entity, which keeps that entity out of the stale archive. The ranking eval needs its `used_at` labels |
| `semantic_enabled` | Blend dense semantic ranking into `search_nodes` for one-project searches without type, status or date filters. Needs the `semantic` extra and `mcp-memory embed`. Off by default |
| `eval_cache_ttl_seconds` | How long a computed ranking-quality report is cached |
| `backup_enabled` | Back up the database on start, every interval and before each heavy dream pass. Also saves each dream agent's prompt and output as `dream-<tier>-<UTC timestamp>.jsonl` beside the backups, pruned like the backups |
| `backup_dir` | Directory holding timestamped database backups |
| `backup_interval_seconds` | How often the server backs up the database |
| `backup_keep_daily` | Days that keep their newest backup. All backups from the last 24 hours are kept |
| `backup_keep_weekly` | ISO weeks that keep their newest backup |
| `backup_keep_monthly` | Months that keep their newest backup |
| `auto_vote_window_seconds` | How soon after a search an edit counts as an automatic `+1` |
| `auto_vote_max_per_day` | Per-entity daily cap on automatic votes |

### Per-scope retention

`set_metadata` with `kind='retention'` gives one project its own window in days. The window overrides the global default for that project only. A negative window means never.

| Setting | Overrides |
|---|---|
| `purge_grace` | `purge_grace_days` |
| `surfaced_retention` | `surfaced_retention_days` |
| `orphan_gc` | No global default. Orphan GC spares an entity updated within this many days |

## Hook plugin

| Setting | Description |
|---|---|
| `workspace_markers` | Directory names that mark a multi-package workspace root, so sibling packages share one project. Markers from other cline-hooks plugins come after these |
| `readonly_agents` | Extra agent types exempt from the memory-update gate |
| `edit_tools` | Extra file-edit tool names, counted at reduced weight toward the gate |
| `wrapper_tools` | Extra tools that run other tool calls. Counted as one call, unless their input names a memory write tool |
| `allow_subagent_writes` | When true, subagents and teammates write memory. Otherwise their memory writes are blocked and their reads still run |
| `uncounted_tools` | Extra bookkeeping tools that are not counted toward the gate |

What the plugin does:

- After wide work, such as a `git commit` or edits to several files, it blocks Stop once per user prompt until a `task/` write. A wake with no user message, such as a fork result, does not reset it. On a frontend with no UserPromptSubmit hook, such as Antigravity, each passing Stop resets it.
- After enough calls since the first file edit, it shows `MEMORY CHECK`, then blocks. The limits are `_MEMORY_*` in [tracker.py](https://github.com/fayers-ai/memory/blob/main/src/mcp_memory/hooks/tracker.py).
- It runs observation [triggers](tools.md#triggers) for every agent, including subagents and calls nested in a wrapper tool. A `mention` trigger needs a frontend with a transcript reader.
- On each user message, it names entities from the task's project and `global` that strongly match the message, each once per agent.

Another cline-hooks plugin can add workspace markers with the `memory_workspace_markers` hook:

```python
from cline_hooks.core.plugin import hookimpl


@hookimpl(optionalhook=True)
def memory_workspace_markers(self) -> frozenset[str]:
    return frozenset({".workspace-root"})
```

## Dreaming

Dreaming curates memory while the server is idle. It runs a headless `pi -p` session when pi and a pi model are available, else `claude -p`. The session connects back to the server. Both tiers are off by default.

- Light (`dream_enabled`): downvotes stale, superseded or duplicate entities and observations. It never deletes.
- Heavy (`dream_heavy_enabled`): also applies the audit's safe fixes and resolves each planned or in-progress `task/` whose observations name one `commit <sha>` or one pull request URL. The commit must be on the default branch (`origin/HEAD`, `origin/main`, `origin/master`, else a checked-out `main` or `master`) of the local repo holding its `location`, else of a repo registered to its project. The pull request must have merged on that default branch of the one such repo whose `origin` has the URL's host, owner and repo. It ignores a pull request URL or issue that follows "depends on", "blocked by", "after", "see", "upstream" or a similar word in its sentence. It skips a task naming more than one, a commit that landed before the task was created, a pull request that merged more than a day before, and reverted work. A task naming neither is resolved when the one GitHub issue it names (as a URL or `owner/repo#N`) closed as completed, read with `gh`, else when exactly one pull request merged on those repos has a title or branch that reads as the task's name (`task/remove-x` and `feat: remove x (#12)`). The audit plan has a `review_stale_task` step for each planned `task/` left untouched past `PLANNED_REVIEW_DAYS` that no live, unarchived entity has a relation to. It suggests `keep` for a task with a user observation, a positive vote, or an issue that is open, closed with no reason or unreadable, `resolve` for an issue closed as completed, and `archive` otherwise. Then it merges, trims, splits, relinks and soft-deletes wrong content, with reversible tools only. It never deletes an entity with live `depends-on` or `implements` links. While it is on and a `pi` or `claude` CLI is on `PATH`, the hook skips the "HEAVY DREAM DUE" nudge.

Each tier runs once per idle period, one pass at a time. To run a pass now, even with its tier off, use the visualiser's Run light or Run heavy button, or `mcp-memory dream light|heavy`. The command shows the pass's agent session, its text and tool calls, until the pass ends. Then it prints the result, action counts and usage. It exits non-zero when the server is down or refuses, or the pass fails. On a terminal, `mcp-memory dream heavy` instead holds the server's dream slot, so no other pass runs during the session. It exits non-zero when the server is down or a pass is running. Then it backs up the database when backups are on, and starts an interactive `pi`, else `claude`, session with the heavy-dream checklist. That session runs `mcp-memory utils audit --all-projects --apply`, then may move entities across scopes, change task status, write outcome summaries, extract patterns and check steering files. It asks the user whether each open task with no commit or merged pull request is done. `--detach` starts the pass on the server and returns at once. Ctrl-C stops following, and the pass keeps running on the server. `/api/dream` returns a pass's changes as `progress` and its usage as `last_pass.metrics`. `/api/dream?session=N` adds the pass's session lines from line N as `session`. A failed agent's exit code, stderr and stdout tail go to the server log.

| Setting | Description |
|---|---|
| `capture_enabled` | Queue each finished conversation turn. The distill tier turns the queue into observations when idle, at the `dream_idle_seconds` and `dream_poll_seconds` cadence. Off by default |
| `dream_enabled` | Enable the light tier |
| `dream_idle_seconds` | Idle time before the light pass fires |
| `dream_poll_seconds` | How often to check whether it is due |
| `dream_model` | Full `claude-<family>-<version>` model id, not an alias |
| `dream_timeout` | Timeout per pass, seconds |
| `dream_max_votes` | Advisory cap on entities and observations demoted per pass |
| `dream_heavy_enabled` | Enable the heavy tier and turn off the heavy-dream nudge |
| `dream_heavy_idle_seconds` | Idle time before the heavy pass fires |
| `dream_heavy_poll_seconds` | How often to check whether it is due |
| `dream_heavy_model` | Full `claude-<family>-<version>` model id, not an alias |
| `dream_heavy_timeout` | Timeout per pass, seconds |
| `dream_heavy_max_ops` | Advisory cap on merges, demotions, deletes, renames, links and trims per pass |
| `dream_pi_model_light` | Pi model for the light tier, as `provider/id` |
| `dream_pi_model_heavy` | Pi model for the heavy tier, as `provider/id` |
| `dream_pi_extensions` | Pi extension paths to load, for a model provider that an extension supplies |
| `dream_agent_dir` | The pi dream agent directory. Defaults to `dream-agent` in the config folder |

The `dream_model` and `dream_heavy_model` settings apply to `claude -p` only.

Pi runs from its own dream agent directory. The server creates it on first use, with links to your pi `auth.json` and `models.json`.

- `settings.json` starts empty and is yours to edit. The server never overwrites it.
- `mcp.json` holds only the memory server, with the `x-mcp-memory-dream` header. The server removes any other server you add, and keeps your other settings on the memory server (such as `timeout`) and other top-level keys.
- A tier's pi model is the first set of: its `dream_pi_model_*` setting, `dreamModelLight` or `dreamModelHeavy` in `settings.json`, then your pi default model. When none is set, or pi cannot find the model, the pass uses `claude -p`, or fails if `claude` is not on `PATH`.
