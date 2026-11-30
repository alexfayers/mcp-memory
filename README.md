# mcp-memory

![tool output](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/llm-prompts/mcp-memory/benchmark-badge/size.json)
![recall@10](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/llm-prompts/mcp-memory/benchmark-badge/ranking.json)

An MCP server that gives coding agents a per-project memory. It keeps a knowledge graph in SQLite and serves it on localhost.

## Install

Needs Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
uv tool install "git+https://github.com/llm-prompts/mcp-memory.git"
```

## Quick start

```bash
mcp-memory setup-service          # run the server in the background
mcp-memory install claude-code    # point an agent at it
```

`mcp-memory install --help` lists the agents. For any other client, use the configured `url`, or `http://localhost:<port>/mcp` when no `url` is set.

Other commands:

```bash
mcp-memory restart                # restart the service
mcp-memory utils audit --all-projects   # graph hygiene report
mcp-memory export <file>          # back up to JSON
mcp-memory import <file>          # merge projects from an export
```

`mcp-memory --help` lists the rest. With no arguments it runs the server in the foreground.

## Config

Settings are in `~/.config/mcp-memory/config.toml` (under `$XDG_CONFIG_HOME` when set). The common ones:

- `db_path`: the database file. `MCP_MEMORY_DB_PATH` overrides it
- `port`: the HTTP port. `MCP_MEMORY_PORT` overrides it
- `no_service`: when true, `setup-service` and `install` leave launchd and systemd alone. Use it when you run the server yourself
- `dream_enabled`, `dream_heavy_enabled`: curate memory while idle

`mcp-memory settings schema` prints every setting. See [configuration](docs/configuration.md).

## As an llm-prompts overlay

mcp-memory ships rules and skills for [llm-prompts](https://github.com/llm-prompts/llm-prompts) and a hook plugin for [cline-hooks](https://github.com/llm-prompts/cline-hooks). Add this to `~/.config/llm-prompts/config.toml`, then run `llm-prompts setup`:

```toml
[[tools]]
name = "mcp-memory"
source = "git+https://github.com/llm-prompts/mcp-memory.git"
```

## Docs

- [Configuration](docs/configuration.md): all environment variables, the hook plugin and dreaming
- [Commands](docs/commands.md): every command, the service and the visualiser
- [Tools](docs/tools.md): the MCP tools
- [Telemetry](docs/telemetry.md): what is sent
- [Contributing](CONTRIBUTING.md)
