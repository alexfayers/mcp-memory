# Commands

`mcp-memory` with no arguments runs the server in the foreground. Run `mcp-memory <command> --help` for flags.

`utils audit`, `utils eval`, `utils metrics`, `export` and `import` call the running server at `MCP_MEMORY_URL` and fail when it is not reachable. `utils migrate-db` and `utils restore` work on the database file directly.

| Command | What it does |
|---|---|
| `setup-service [--port] [--db-path]` | Install the background service |
| `restart` | Restart the service |
| `install <target>` | Register the server with an agent |
| `uninstall copilot [--mcp-config]` | Remove the server from VS Code's `mcp.json` |
| `teardown [--agent ...] [--keep-service] [--kiro-agent-config ...]` | Remove the service and the server from agent configs, keeping the database. `--agent` and `--kiro-agent-config` repeat |
| `utils audit` | Hygiene report on the graph |
| `utils eval` | Search ranking quality |
| `utils metrics` | Tool usage report |
| `export` / `import` | Back up or merge projects |
| `utils restore` | Replace the database with a backup |
| `utils migrate-db` | Move the database to the default path |

## install

`mcp-memory install <target>` registers the server at `http://localhost:<port>/mcp`. It takes `--port`, which defaults to `MCP_MEMORY_PORT`, then the installed service's port, then `8000`.

| Target | What it does |
|---|---|
| `claude-code` | runs `claude mcp add` |
| `codex` | runs `codex mcp add` |
| `antigravity` | runs `agy mcp add` |
| `pi` | patches `mcp.json` in `~/.pi/agent` (or `$PI_CODING_AGENT_DIR`) |
| `opencode` | patches `opencode.json` in `$OPENCODE_CONFIG_DIR` (or `$XDG_CONFIG_HOME/opencode`, `~/.config/opencode`). It never rewrites an `opencode.jsonc` |
| `kiro <agent-config.json>` | patches the given Kiro agent JSON |

## Service

`setup-service` installs a launchd job on macOS or a systemd unit on Linux (needs sudo). It takes `--port` (default 8000) and `--db-path` (default `MCP_MEMORY_DB_PATH`, else `mcp-memory/data/memory.db` in the llm-prompts root). Re-running it without `--port` keeps the installed service's port. With `MCP_MEMORY_NO_SERVICE` true it does nothing.

It will not replace a `com.mcp-memory` job loaded from another plist, or on Linux an existing unit while `HOME` is not your real home.

| | macOS | Linux |
|---|---|---|
| File | `~/Library/LaunchAgents/com.mcp-memory.plist` | `/etc/systemd/system/mcp-memory.service` |
| Restart | `mcp-memory restart` | `mcp-memory restart` |
| Stop | `launchctl bootout "gui/$(id -u)/com.mcp-memory"` | `sudo systemctl stop mcp-memory` |
| Uninstall | stop, then delete the plist | `sudo systemctl disable --now mcp-memory`, delete the unit, `sudo systemctl daemon-reload` |

Logs go to `mcp-memory.log` next to the database.

## audit

```bash
mcp-memory utils audit --project <scope>
mcp-memory utils audit --all-projects --propose-plan
```

Read-only unless `--apply` is given. Prints JSON listing orphans, misused `project` entities, unprefixed names, ghost scopes, oversized entities, `task belongs-to project` relations, star-graph tasks and strongly downvoted entities.

`--propose-plan` prints `{"steps": [...]}` of fix-up tool calls instead. Each step has `needs_review`:

- `false`: deterministic steps such as renames, merging an unprefixed entity into its live prefixed twin, and linking an orphan `feature/` to its project root.
- `true`: orphan relinks, deletes, merging an observation contained in a longer one, a twin that is archived or soft-deleted, `consider_split` advice (an entity mixing scopes) and every trim. A trim is a soft delete, restorable with `restore_observations`.

`--apply` implies `--propose-plan`. It runs the `false` steps and archives stale resolved entities, then prints `{"applied": [...], "steps": [...]}` with the steps left.

## eval

```bash
mcp-memory utils eval [--k 10] [--since 7d] [--min-content-tokens N]
```

Read-only. Scores search ranking from recorded retrieval telemetry: mean precision, recall, nDCG and success at `k`, plus MRR. `--since` takes `30m`, `1h`, `7d`, `2w`, `3mo` or an ISO date. `--min-content-tokens` skips queries with fewer words than `N`.

## metrics

```bash
mcp-memory utils metrics [--since 7d]
```

Prints JSON per tool: call count, mean and median input and output bytes, and option use. It also totals the bytes and gives an input/output ratio (`null` with no output). Bytes stand in for tokens.

## export and import

```bash
mcp-memory export <output_path>

mcp-memory import <input_path>                           # list projects in the file
mcp-memory import <input_path> --project a,b [--dry-run] # merge them in
```

Export writes every live project to one JSON file: entities with type, status, timestamps, votes and location, observations with hashes and votes, relations, paths and groups. Soft-deleted items and telemetry are left out.

Import only adds, so it is safe to re-run. An existing entity keeps its status, timestamps and location, gains missing observations and keeps the higher vote score. A name used by another entity type is skipped and reported. Paths are not imported. The summary prints them so you can register them with `set_metadata`.

## restore

```bash
mcp-memory utils restore <backup_file>
```

Replaces the database with a backup. Stop the server first. Backups are in `MCP_MEMORY_BACKUP_DIR` as `<db name>-<UTC timestamp>.db`. The replaced database and its WAL files are copied there first, even when damaged.

## migrate-db

```bash
mcp-memory utils migrate-db [--source <path>]
```

Moves the database to the default path and repoints the service at it, so the hook plugin and the service use the same file. The plugin does not read `MCP_MEMORY_DB_PATH`.

- It stops the service, and reads the current path from it or from `--source`.
- Until the move, the server and the hooks use the database at the old default path.
- It refuses to overwrite a non-empty database, and stops if a server runs without a service.
- With no service and `MCP_MEMORY_DB_PATH` set, it leaves that database in place.
- A move from the old default `~/.local/share/mcp-memory` copies that folder's other files and keeps the old ones.
- `llm-prompts update` runs it after an mcp-memory update.

## Visualiser

`http://localhost:8000/visualise` shows the memory graph, search, voting, ranking quality, tool usage and dreaming status.
