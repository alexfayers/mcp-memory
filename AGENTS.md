# Agent instructions

Rules for changing this repo. The README and `docs/` are for users.

## Build and test

- `uv sync` installs the dev environment. To edit [cline-hooks](https://github.com/alexfayers/cline-hooks) too, clone it as a sibling and run `uv pip install -e ../cline-hooks` after `uv sync`.
- `just` runs every check. Run it before every commit. CI runs the same checks.
  - `just lint`: `ruff check --fix` and `ruff format`.
  - `just type-check`: `mypy --strict`.
  - `just naming-check`: the storage submodule naming check.
  - `just test`: `pytest`. `just js-test`: the JS tests.

## Benchmark

- CI measures tool output size, ranking and latency on the base and the PR, and posts the change as a PR comment.
- It fails on size growth unless the PR has the `size-increase-accepted` label. It fails on a recall, success or MRR drop unless the PR has the `ranking-drop-accepted` label. Unreachable queries and latency never gate.
- When a PR changes the benchmark, the old benchmark gates the base and PR code. The comment also compares the old and new benchmarks under the PR code.
- `just bench-diff [ref]` runs the same comparison locally (default `origin/main`). `just baseline` writes the current numbers to `tests/eval/baseline.json` (untracked).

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

## Commits

- One line, conventional commits with a scope where it fits (`fix(prompts): ...`), no body. Match `git log --oneline -20`.

## Pull requests

- `main` is protected and merges by squash only.
- Title: `type: subject`. Body: bullets that say what changed and why, not how. No restating the diff, no process notes, no filler.
- List a PR that must merge first as a `Depends on <PR URL>` line. The `check-dependencies` check fails until that PR merges, and re-checks when it closes.

## Copilot review

- The four files under `.github/instructions/` (`review`, `python`, `typescript` and `prompts`) are copies from `alexfayers/llm-prompts-ci`, updated by a bot PR (`bot/copilot-review-rules`). Edit them there.
- Copilot approvals do not count toward `min-reviews` labels.
