# Commands

`mcp-memory` with no arguments runs the server in the foreground. Run `mcp-memory <command> --help` for flags.

`utils audit`, `utils eval`, `utils metrics`, `export` and `import` call the running server at `MCP_MEMORY_URL` and fail when it is not reachable. `utils migrate-db` and `utils restore` work on the database file directly.

| Command | What it does |
|---|---|
| `setup-service` | Install the background service |
| `restart` | Restart the service |
| `dream` | Run a dream pass now on the running server, or a heavy dream with you on a terminal |
| `install <target>` | Register the server with an agent |
| `uninstall copilot` | Remove the server from VS Code's `mcp.json` |
| `teardown` | Remove the service and the server from agent configs, keeping the database |
| `utils audit` | Hygiene report on the graph |
| `utils eval` | Search ranking quality |
| `utils metrics` | Tool usage report |
| `utils telemetry-flush` | Send the running server's pending usage telemetry now |
| `embed` | Embed new and changed entities for semantic search (needs the `semantic` extra) |
| `export` / `import` | Back up or merge projects |
| `utils restore` | Replace the database with a backup |
| `utils migrate-db` | Move the database to the default path |
| `settings schema` | Print the JSON schema of the config file settings |

## install

`mcp-memory install <target>` registers the server with an agent at the configured `url`, or `http://localhost:<port>/mcp` when no `url` is set. `mcp-memory install --help` lists the targets.

## Service

`setup-service` installs a launchd job on macOS or a systemd unit on Linux (needs sudo). Re-running it without `--port` keeps the installed service's port. With `no_service` true in the config file it does nothing.

It will not replace a `com.mcp-memory` job loaded from another plist, or on Linux an existing unit while `HOME` is not your real home.

| | macOS | Linux |
|---|---|---|
| File | `~/Library/LaunchAgents/com.mcp-memory.plist` | `/etc/systemd/system/mcp-memory.service` |
| Restart | `mcp-memory restart` | `mcp-memory restart` |
| Stop | `launchctl bootout "gui/$(id -u)/com.mcp-memory"` | `sudo systemctl stop mcp-memory` |
| Uninstall | stop, then delete the plist | `sudo systemctl disable --now mcp-memory`, delete the unit, `sudo systemctl daemon-reload` |

Logs go to `mcp-memory.log` in the state folder.

## audit

```bash
mcp-memory utils audit --project <scope>
mcp-memory utils audit --all-projects --propose-plan
```

Read-only unless `--apply` is given. Prints a JSON report of graph hygiene problems.

`--propose-plan` prints `{"steps": [...]}` of fix-up tool calls instead. A step with `needs_review: false` is safe to apply unreviewed. Every trim is a soft delete, restorable with `restore_observations`.

`--apply` implies `--propose-plan`. It runs the `false` steps, resolves tasks that git shows done as the heavy dream does, and archives stale resolved entities, then prints `{"applied": [...], "steps": [...]}` with the steps left.

## eval

```bash
mcp-memory utils eval
```

Read-only. Scores search ranking from recorded retrieval telemetry.

## metrics

```bash
mcp-memory utils metrics
```

Prints JSON usage per tool: call counts, input and output bytes, and option use. Bytes stand in for tokens.

## export and import

```bash
mcp-memory export <output_path>

mcp-memory import <input_path>                           # list projects in the file
mcp-memory import <input_path> --project a,b [--dry-run] # merge them in
```

Export writes every live project to one JSON file. Soft-deleted items and telemetry are left out.

Import only adds, so it is safe to re-run. An existing entity keeps its status, timestamps and location, gains missing observations and keeps the higher vote score. A name used by another entity type is skipped and reported. Paths are not imported. The summary prints them so you can register them with `set_metadata`.

## restore

```bash
mcp-memory utils restore <backup_file>
```

Replaces the database with a backup. Stop the server first. Backups are in `backup_dir` as `<db name>-<UTC timestamp>.db`. The replaced database and its WAL files are copied there first, even when damaged.

## migrate-db

```bash
mcp-memory utils migrate-db [--source <path>]
```

Moves the database to the default path and repoints the service at it, so the hook plugin and the service use the same file. The plugin does not read `MCP_MEMORY_DB_PATH`.

- It stops the service, and reads the current path from it or from `--source`.
- It refuses to overwrite a non-empty database, and stops if a server runs without a service.
- With no service and `MCP_MEMORY_DB_PATH` or `db_path` set, it leaves that database in place.
- The server and the hooks no longer fall back to the old `~/.local/share/llm-prompts/mcp-memory/data`. A database still there that no service names moves only with `--source`, before the new default database gets writes. Only the database and its sidecars move. The rest of that folder and the old dream agent folder stay put.
- `llm-prompts update` runs it after an mcp-memory update.

## Visualiser

`http://localhost:<port>/visualise` shows the memory graph and the server's status.

- Browse opens on a search box. Facets filter the results by project, type, status and, for search results, provenance. An entity's pane shows its neighbours graph to one or two hops.
- Map (`#~map`, or press `m`) shows the full graph.
- Agents (press `a`) opens a drawer with the live activity feed, call metrics, retrieval quality and the dream controls.
- `/` focuses the search box. `Escape` closes the drawer, then the entity.
