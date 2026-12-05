# Agent instructions

Rules for changing this repo. The README and `docs/` are for users.
Rules shared by every repo, such as commits, PRs and Copilot review, are in [.github/AGENTS.shared.md](.github/AGENTS.shared.md).

## Build and test

- `uv sync` installs the dev environment. To edit [cline-hooks](https://github.com/fayers-ai/hooks) too, clone it as a sibling and run `uv pip install -e ../cline-hooks` after `uv sync`.
- `just` runs every check. Run it before every commit. CI runs the same checks. `just --list` lists the recipes.

## Benchmark

- CI compares the base and the PR on the benchmark and posts the result as a PR comment. The `benchmark` job in `.github/workflows/ci.yml` sets what gates and which labels accept a regression.
- `just bench-diff [ref]` runs the same comparison locally (default `origin/main`). `just baseline` writes the current numbers to `tests/eval/baseline.json` (untracked).
- `just bench-beir --base 10,1,1,1 [--head W] [datasets]` compares two bm25 column-weight sets on public BEIR datasets (scifact, nfcorpus, arguana, scidocs by default) through the real search path, with paired bootstrap 95% intervals. The head defaults to the current weights. It downloads the datasets once into `~/.cache/mcp-memory-beir` and builds each database fresh in a temporary directory.
- `just bench-beir-diff [ref]` scores every query of the BEIR datasets in `beir_diff_datasets` with this checkout's search and with ref's (default `origin/main`) and compares them per query. It runs only when `ranking_paths` in the `justfile` changed, and fails when the pooled nDCG@10 interval lies wholly below zero. The `beir-ranking` CI job runs it on every PR, and the `ranking-drop-accepted` label accepts a drop.

## Visualiser

- The page's TypeScript lives in `frontend/src/`. esbuild bundles it into the committed `src/mcp_memory/static/visualise.js`, served at `/visualise/app.js`. The markup and CSS stay in `src/mcp_memory/templates/visualise.html`.
- Developing it needs Node and pnpm, at the versions in `.node-version` and `package.json`. After editing `frontend/src/`, run `just js-build` and commit the bundle. `just` fails when the bundle is stale.

## Visualiser performance

- `just measure-visualise [url]` reports the graph page's load time, frame rate and long tasks while it settles, idles, zooms and pans. The default URL is the map view, `http://localhost:8000/visualise#~map`.
- Add `--headed --channel chrome` to render on the GPU in the installed Google Chrome. Headless Chromium renders in software.

## Observation budgeting

- `max_observation_chars` trims observations after ranking, so it MUST NOT change ranking. `tests/test_ranking_eval.py::TestBudgetingIsOrthogonalToRanking` guards this.
- To check against real data, compare on one frozen copy of the database, never two live runs. The `surfaced_entities` table grows between runs.
  1. Copy the database: `cp "$(uv run python -c 'from mcp_memory.config import get_db_path; print(get_db_path())')" /tmp/mem-snapshot.db`.
  2. Serve the copy: `MCP_MEMORY_DB_PATH=/tmp/mem-snapshot.db MCP_MEMORY_PORT=8765 uv run mcp-memory`.
  3. Run `MCP_MEMORY_URL=http://localhost:8765/mcp uv run mcp-memory utils eval --k 5 --min-content-tokens 2`.
  4. `git stash`, restart the server on a fresh copy (startup can change the database), and run the same command. The two reports MUST match. Then `git stash pop`.
- To measure the bytes saved, compare unlimited (`-1`) with the default on the same copy:

```sh
MCP_MEMORY_DB_PATH=/tmp/mem-snapshot.db uv run python - <<'PY'
from mcp_memory.payload import payload_size
from mcp_memory.server import search_nodes

for project, query in [("global", "user preferences"), ("mcp-memory", "budgeting")]:
    full = payload_size(search_nodes(project, query, max_observation_chars=-1).structured_content)
    default = payload_size(search_nodes(project, query).structured_content)
    print(f"{project!r} {query!r}: full={full} default={default} saved={full - default}")
PY
```
