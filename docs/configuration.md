# Configuration

All settings are environment variables. The server reads the Server and Dreaming tables. The hook plugin reads its table from the agent's environment. To find a default, search the [source](https://github.com/alexfayers/mcp-memory/tree/main/src/mcp_memory) for the variable name. Some limits are fixed in code: the archive age (`ARCHIVE_STALE_DAYS` in [ranking.py](https://github.com/alexfayers/mcp-memory/blob/main/src/mcp_memory/storage/pure/ranking.py)) and the GC vote floor (`GC_DOWNVOTE_FLOOR` in [maintenance.py](https://github.com/alexfayers/mcp-memory/blob/main/src/mcp_memory/storage/operations/maintenance.py)).

`mcp-memory setup-service` copies `MCP_MEMORY_PURGE_*`, `MCP_MEMORY_GC_*`, `MCP_MEMORY_SURFACED_RETENTION_DAYS`, `MCP_DREAM_*`, `DO_NOT_TRACK` and `LLM_PROMPTS_NO_TELEMETRY` from your shell into the service. An unset `MCP_DREAM_*`, `DO_NOT_TRACK` or `LLM_PROMPTS_NO_TELEMETRY` keeps the installed value. Set any other variable in the plist or unit.

## Server

| Variable | Description |
|---|---|
| `MCP_MEMORY_DB_PATH` | Database file |
| `MCP_MEMORY_PORT` | HTTP port |
| `MCP_MEMORY_URL` | URL that dream passes, the hook plugin and the CLI use to reach the server. Overrides `MCP_MEMORY_PORT` and the installed service's port |
| `MCP_MEMORY_NO_SERVICE` | When true (`1`, `true`, `yes` or `on`), `setup-service` and `install` leave launchd and systemd alone. They install no service and remove no retired one |
| `MCP_MEMORY_MAX_OBSERVATION_CHARS` | Per-entity observation character budget for reads, highest-voted first. Negative means unlimited. `0` keeps only the highest-voted observation and notes that the rest were left out |
| `MCP_MEMORY_DEDUPE_TURNS` | Tool calls for which a read shows observations it already returned in the same context window as hashes in `seen`. `0` disables |
| `MCP_MEMORY_STRICT_POLICY` | Reject project-scoped `user-preferences` and direct `task -> project` relations |
| `MCP_MEMORY_SWEEP_INTERVAL_SECONDS` | How often the maintenance sweep runs. It also runs once at startup |
| `MCP_MEMORY_ARCHIVE_ENABLED` | Sweep: archive resolved entities left untouched for a long time, unless they were surfaced and then acted on |
| `MCP_MEMORY_GC_ENABLED` | Sweep: soft-delete strongly downvoted orphan entities with no live incoming relation |
| `MCP_MEMORY_PURGE_ENABLED` | Sweep: permanently delete items soft-deleted before the grace window. Nothing else removes them for good |
| `MCP_MEMORY_PURGE_GRACE_DAYS` | Grace window for the purge |
| `MCP_MEMORY_CALL_METRICS_ENABLED` | Record per-call usage metrics (byte sizes and option usage) |
| `MCP_MEMORY_CALL_METRICS_RETENTION_DAYS` | Days to keep call metrics |
| `MCP_MEMORY_SURFACED_RETENTION_DAYS` | Days to keep retrieval telemetry. Negative means forever. The ranking eval needs its `used_at` labels |
| `MCP_MEMORY_EVAL_CACHE_TTL_SECONDS` | How long a computed ranking-quality report is cached |
| `MCP_MEMORY_BACKUP_ENABLED` | Back up the database on start, every interval and before each heavy dream pass. Also saves each dream agent's prompt and output as `dream-<tier>-<UTC timestamp>.jsonl` beside the backups, pruned like the backups |
| `MCP_MEMORY_BACKUP_DIR` | Directory holding timestamped database backups |
| `MCP_MEMORY_BACKUP_INTERVAL_SECONDS` | How often the server backs up the database |
| `MCP_MEMORY_BACKUP_KEEP_DAILY` | Days that keep their newest backup. All backups from the last 24 hours are kept |
| `MCP_MEMORY_BACKUP_KEEP_WEEKLY` | ISO weeks that keep their newest backup |
| `MCP_MEMORY_BACKUP_KEEP_MONTHLY` | Months that keep their newest backup |
| `MCP_AUTO_VOTE_WINDOW_SECONDS` | How soon after a search an edit counts as an automatic `+1` |
| `MCP_AUTO_VOTE_MAX_PER_DAY` | Per-entity daily cap on automatic votes |

### Per-scope retention

`set_metadata` with `kind='retention'` gives one project its own window in days. The window overrides the global default for that project only. A negative window means never.

| Setting | Overrides |
|---|---|
| `purge_grace` | `MCP_MEMORY_PURGE_GRACE_DAYS` |
| `surfaced_retention` | `MCP_MEMORY_SURFACED_RETENTION_DAYS` |
| `orphan_gc` | No global default. Orphan GC spares an entity updated within this many days |

## Hook plugin

| Variable | Description |
|---|---|
| `MCP_MEMORY_WORKSPACE_MARKERS` | Comma-separated directory names that mark a multi-package workspace root, so sibling packages share one project. Markers from other cline-hooks plugins come after these |
| `MCP_MEMORY_READONLY_AGENTS` | Extra agent types exempt from the memory-update gate |
| `MCP_MEMORY_EDIT_TOOLS` | Extra file-edit tool names, counted at reduced weight toward the gate |
| `MCP_MEMORY_WRAPPER_TOOLS` | Extra tools that run other tool calls. Counted as one call, unless their input names a memory write tool |
| `MCP_MEMORY_ALLOW_SUBAGENT_WRITES` | Set to let subagents and teammates write memory. Unset, their memory writes are blocked and their reads still run |
| `MCP_MEMORY_UNCOUNTED_TOOLS` | Extra bookkeeping tools that are not counted toward the gate |

What the plugin does:

- After wide work, such as a `git commit` or edits to several files, it blocks Stop once until a `task/` write.
- After enough calls since the first file edit, it shows `MEMORY CHECK`, then blocks. The limits are `_MEMORY_*` in [tracker.py](https://github.com/alexfayers/mcp-memory/blob/main/src/mcp_memory/hooks/tracker.py).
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

Dreaming curates memory while the server is idle. It runs a headless `pi -p` session when pi and a pi model are available, else `claude -p`. The session connects back to the server. Both tiers are off by default. Set the variables, then run `mcp-memory setup-service`.

- Light (`MCP_DREAM_ENABLED`): downvotes stale, superseded or duplicate entities and observations. It never deletes.
- Heavy (`MCP_DREAM_HEAVY_ENABLED`): also applies the audit's safe fixes, then merges, trims, splits, relinks and soft-deletes wrong content, with reversible tools only. It never deletes an entity with live `depends-on` or `implements` links. While it is on and a `pi` or `claude` CLI is on `PATH`, the hook skips the "MEMORY REVIEW DUE" nudge.

Each tier runs once per idle period, one pass at a time. To run a pass now, even with its tier off, use the visualiser's Run light or Run heavy button, or `mcp-memory dream light|heavy`. The command exits non-zero when the server is down or refuses, and `--wait` prints the pass's changes, result, action counts and usage. `/api/dream` returns a pass's changes as `progress` and its usage as `last_pass.metrics`. A failed agent's exit code, stderr and stdout tail go to the server log.

| Variable | Description |
|---|---|
| `MCP_DREAM_ENABLED` | Enable the light tier |
| `MCP_DREAM_IDLE_SECONDS` | Idle time before the light pass fires |
| `MCP_DREAM_POLL_SECONDS` | How often to check whether it is due |
| `MCP_DREAM_MODEL` | Full `claude-<family>-<version>` model id, not an alias |
| `MCP_DREAM_TIMEOUT` | Timeout per pass, seconds |
| `MCP_DREAM_MAX_VOTES` | Advisory cap on entities and observations demoted per pass |
| `MCP_DREAM_HEAVY_ENABLED` | Enable the heavy tier and turn off the memory-review nudge |
| `MCP_DREAM_HEAVY_IDLE_SECONDS` | Idle time before the heavy pass fires |
| `MCP_DREAM_HEAVY_POLL_SECONDS` | How often to check whether it is due |
| `MCP_DREAM_HEAVY_MODEL` | Full `claude-<family>-<version>` model id, not an alias |
| `MCP_DREAM_HEAVY_TIMEOUT` | Timeout per pass, seconds |
| `MCP_DREAM_HEAVY_MAX_OPS` | Advisory cap on merges, demotions, deletes, renames, links and trims per pass |
| `MCP_DREAM_PI_MODEL_LIGHT` | Pi model for the light tier, as `provider/id` |
| `MCP_DREAM_PI_MODEL_HEAVY` | Pi model for the heavy tier, as `provider/id` |
| `MCP_DREAM_PI_EXTENSIONS` | Comma-separated pi extension paths to load, for a model provider that an extension supplies |
| `MCP_DREAM_AGENT_DIR` | The pi dream agent directory |

The `MCP_DREAM_MODEL` and `MCP_DREAM_HEAVY_MODEL` variables apply to `claude -p` only.

Pi runs from its own dream agent directory. The server creates it on first use, with links to your pi `auth.json` and `models.json`.

- `settings.json` starts empty and is yours to edit. The server never overwrites it.
- `mcp.json` holds only the memory server, with the `x-mcp-memory-dream` header. The server removes any other server you add, and keeps your other settings on the memory server (such as `timeout`) and other top-level keys.
- A tier's pi model is the first set of: its `MCP_DREAM_PI_MODEL_*` variable, `dreamModelLight` or `dreamModelHeavy` in `settings.json`, then your pi default model. When none is set, or pi cannot find the model, the pass uses `claude -p`, or fails if `claude` is not on `PATH`.
