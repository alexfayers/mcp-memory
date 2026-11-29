# Configuration

All settings are environment variables. The server reads the Server and Dreaming tables. The hook plugin reads its table from the agent's environment.

`mcp-memory setup-service` copies `MCP_MEMORY_PURGE_*`, `MCP_MEMORY_GC_*`, `MCP_MEMORY_SURFACED_RETENTION_DAYS`, `MCP_DREAM_*`, `DO_NOT_TRACK` and `LLM_PROMPTS_NO_TELEMETRY` from your shell into the service. An unset `MCP_DREAM_*`, `DO_NOT_TRACK` or `LLM_PROMPTS_NO_TELEMETRY` keeps the installed value. Set any other variable in the plist or unit.

## Server

| Variable | Description | Default |
|---|---|---|
| `MCP_MEMORY_DB_PATH` | Database file | `mcp-memory/data/memory.db` in the llm-prompts root (`$LLM_PROMPTS_HOME`, else `$XDG_DATA_HOME/llm-prompts`, else `~/.local/share/llm-prompts`) |
| `MCP_MEMORY_PORT` | HTTP port | `8000` |
| `MCP_MEMORY_URL` | URL that dream passes, the hook plugin and the CLI use to reach the server. Overrides `MCP_MEMORY_PORT` and the installed service's port | from the port |
| `MCP_MEMORY_NO_SERVICE` | When true (`1`, `true`, `yes` or `on`), `setup-service` and `install` leave launchd and systemd alone. They install no service and remove no retired one | off |
| `MCP_MEMORY_MAX_OBSERVATION_CHARS` | Per-entity observation character budget for reads, highest-voted first. Negative means unlimited. `0` keeps only the highest-voted observation and notes that the rest were left out | `2000` |
| `MCP_MEMORY_DEDUPE_TURNS` | Tool calls for which a read shows observations it already returned in the same context window as hashes in `seen`. `0` disables | `40` |
| `MCP_MEMORY_STRICT_POLICY` | Reject project-scoped `user-preferences` and direct `task -> project` relations | off |
| `MCP_MEMORY_SWEEP_INTERVAL_SECONDS` | How often the maintenance sweep runs. It also runs once at startup | `43200` |
| `MCP_MEMORY_ARCHIVE_ENABLED` | Sweep: archive resolved entities untouched for 56+ days, unless they were surfaced and then acted on | `true` |
| `MCP_MEMORY_GC_ENABLED` | Sweep: soft-delete orphan entities with a vote score of `-10` or lower and no live incoming relation | off |
| `MCP_MEMORY_PURGE_ENABLED` | Sweep: permanently delete items soft-deleted before the grace window. Nothing else removes them for good | off |
| `MCP_MEMORY_PURGE_GRACE_DAYS` | Grace window for the purge | `30` |
| `MCP_MEMORY_CALL_METRICS_ENABLED` | Record per-call usage metrics (byte sizes and option usage) | `true` |
| `MCP_MEMORY_CALL_METRICS_RETENTION_DAYS` | Days to keep call metrics | `90` |
| `MCP_MEMORY_SURFACED_RETENTION_DAYS` | Days to keep retrieval telemetry. Negative means forever. The ranking eval needs its `used_at` labels | `-1` |
| `MCP_MEMORY_EVAL_CACHE_TTL_SECONDS` | How long a computed ranking-quality report is cached | `300` |
| `MCP_MEMORY_BACKUP_ENABLED` | Back up the database on start, every interval and before each heavy dream pass. Also saves each dream agent's prompt and output as `dream-<tier>-<UTC timestamp>.jsonl` beside the backups, pruned like the backups | `true` |
| `MCP_MEMORY_BACKUP_DIR` | Directory holding timestamped database backups | `backups` beside the database |
| `MCP_MEMORY_BACKUP_INTERVAL_SECONDS` | How often the server backs up the database | `21600` |
| `MCP_MEMORY_BACKUP_KEEP_DAILY` | Days that keep their newest backup. All backups from the last 24 hours are kept | `7` |
| `MCP_MEMORY_BACKUP_KEEP_WEEKLY` | ISO weeks that keep their newest backup | `4` |
| `MCP_MEMORY_BACKUP_KEEP_MONTHLY` | Months that keep their newest backup | `6` |
| `MCP_AUTO_VOTE_WINDOW_SECONDS` | How soon after a search an edit counts as an automatic `+1` | `1800` |
| `MCP_AUTO_VOTE_MAX_PER_DAY` | Per-entity daily cap on automatic votes | `3` |

### Per-scope retention

`set_metadata` with `kind='retention'` gives one project its own window in days. The window overrides the global default for that project only. A negative window means never.

| Setting | Overrides |
|---|---|
| `purge_grace` | `MCP_MEMORY_PURGE_GRACE_DAYS` |
| `surfaced_retention` | `MCP_MEMORY_SURFACED_RETENTION_DAYS` |
| `orphan_gc` | No global default. Orphan GC spares an entity updated within this many days |

## Hook plugin

| Variable | Description | Default |
|---|---|---|
| `MCP_MEMORY_WORKSPACE_MARKERS` | Comma-separated directory names that mark a multi-package workspace root, so sibling packages share one project. Markers from other cline-hooks plugins come after these | none |
| `MCP_MEMORY_READONLY_AGENTS` | Extra agent types exempt from the memory-update gate | `Explore`, `Plan` |
| `MCP_MEMORY_EDIT_TOOLS` | Extra file-edit tool names, counted at reduced weight toward the gate | `replace_in_file`, `write_to_file` |
| `MCP_MEMORY_WRAPPER_TOOLS` | Extra tools that run other tool calls. Counted as one call, unless their input names a memory write tool | `codemode` |
| `MCP_MEMORY_ALLOW_SUBAGENT_WRITES` | Set to let subagents and teammates write memory. Unset, their memory writes are blocked and their reads still run | unset |
| `MCP_MEMORY_UNCOUNTED_TOOLS` | Extra bookkeeping tools that are not counted toward the gate | the frontend's bookkeeping, skill and message tools |

What the plugin does:

- After wide work (a `git commit`, edits to more than one file, a presented plan or a writer delegation), it blocks Stop once until a `task/` write.
- It shows `MEMORY CHECK` once the weighted call count since the first file edit reaches 8, and blocks at 10.
- It runs observation [triggers](tools.md#triggers) for every agent, including subagents and calls nested in a wrapper tool.
  - A `pattern` trigger blocks once per agent, and the repeat call runs.
  - A `mention` trigger needs a frontend with a transcript reader.
  - An edit that names no replaced text counts every line of the file for a `change` trigger.
  - Each observation shows once per agent, at most 2 per match, best-voted first.
  - Only the first 20,000 characters of a call's input or a turn's text are matched. The plugin checks the server for changed triggers at most every 5 seconds.
- On each user message, it names up to 2 entities from the task's project and `global` that strongly match it, each with its first observation, and each once per agent.
  - A match is strong when its BM25 score reaches 7 times the square root of the message's word count, and its name (without the type prefix) or first observation holds 2 or more of the message's words of 3 or more letters, other than common words.
  - A short reply such as "ok thanks" names nothing. Only the first 20,000 characters are matched.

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

| Variable | Description | Default |
|---|---|---|
| `MCP_DREAM_ENABLED` | Enable the light tier | off |
| `MCP_DREAM_IDLE_SECONDS` | Idle time before the light pass fires | `1800` |
| `MCP_DREAM_POLL_SECONDS` | How often to check whether it is due | `300` |
| `MCP_DREAM_MODEL` | Full `claude-<family>-<version>` model id, not an alias | `claude-sonnet-5-5` (the Bedrock id from `~/.claude/settings.json` `modelOverrides`, when llm-prompts is installed) |
| `MCP_DREAM_TIMEOUT` | Timeout per pass, seconds | `300` |
| `MCP_DREAM_MAX_VOTES` | Advisory cap on entities and observations demoted per pass | `15` |
| `MCP_DREAM_HEAVY_ENABLED` | Enable the heavy tier and turn off the memory-review nudge | off |
| `MCP_DREAM_HEAVY_IDLE_SECONDS` | Idle time before the heavy pass fires | `5400` |
| `MCP_DREAM_HEAVY_POLL_SECONDS` | How often to check whether it is due | `900` |
| `MCP_DREAM_HEAVY_MODEL` | Full `claude-<family>-<version>` model id, not an alias | `claude-opus-5-5` (the Bedrock id from `~/.claude/settings.json` `modelOverrides`, when llm-prompts is installed) |
| `MCP_DREAM_HEAVY_TIMEOUT` | Timeout per pass, seconds | `600` |
| `MCP_DREAM_HEAVY_MAX_OPS` | Advisory cap on merges, demotions, deletes, renames, links and trims per pass | `10` |
| `MCP_DREAM_PI_MODEL_LIGHT` | Pi model for the light tier, as `provider/id` | see below |
| `MCP_DREAM_PI_MODEL_HEAVY` | Pi model for the heavy tier, as `provider/id` | see below |
| `MCP_DREAM_PI_EXTENSIONS` | Comma-separated pi extension paths to load, for a model provider that an extension supplies | none |
| `MCP_DREAM_AGENT_DIR` | The pi dream agent directory | `$XDG_CONFIG_HOME/mcp-memory/dream-agent` |

The `MCP_DREAM_MODEL` and `MCP_DREAM_HEAVY_MODEL` variables apply to `claude -p` only.

Pi runs from its own dream agent directory. The server creates it on first use, with links to your pi `auth.json` and `models.json`.

- `settings.json` starts empty and is yours to edit. The server never overwrites it.
- `mcp.json` holds only the memory server, with the `x-mcp-memory-dream` header. The server removes any other server you add, and keeps your other settings on the memory server (such as `timeout`) and other top-level keys.
- A tier's pi model is the first set of: its `MCP_DREAM_PI_MODEL_*` variable, `dreamModelLight` or `dreamModelHeavy` in `settings.json`, then your pi default model. When none is set, or pi cannot find the model, the pass uses `claude -p`, or fails if `claude` is not on `PATH`.
