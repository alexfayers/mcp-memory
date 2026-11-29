# Telemetry

With [llm-prompts](https://github.com/alexfayers/llm-prompts) installed, the server sends anonymous usage events to PostHog (EU) under llm-prompts' install id. It follows llm-prompts' opt-out. It sends nothing without llm-prompts, or when no llm-prompts command ran in the last day. The llm-prompts README lists the opt-out settings.

Never sent: project names, entity names, tool options, query text, memory contents, paths or hostnames.

Every event carries the OS, the Python version and the version tags. For llm-prompts, cline-hooks, mcp-memory and overlays installed from GitHub, the tags are the newest `origin/main` commit the install holds (`base`), whether it is a local checkout, whether that checkout has uncommitted changes, and how many commits it is ahead of `base`. A commit missing from `origin/main` is never sent.

Size ranges are powers of ten: the database size in MB, and the entity, project, link and linked-entity counts.

| Event | When | What |
|---|---|---|
| Usage | The server is idle for 15 minutes after tool calls since the last report | Per tool: successful and failed calls, median input and output bytes. Counts of searches, searches whose results were used, searches with no result, memory writes, and hook reminders by kind (completion, compact, review, reminder). Links created by relation type, else `other`. The size ranges |
| Ranking | The server is idle for 15 minutes after new searches | Mean precision, MRR, recall, nDCG and success at k, k itself, the scored query count as a range, and the fewest words in a scored query. The size ranges |
| Dream | After each dream pass | The tier, success, duration, the failure reason (`agent_exit`, `timeout`, `auth_failed`, `model_not_found`, `output_rejected`, `no_backend`, `setup_failed`, `backup_failed`, `prepass_failed`, else the error class), actions by kind, and the agent's `cost_usd`, `input_tokens`, `output_tokens`, `cache_read_tokens`, `cache_creation_tokens` and `num_turns` when it gave them |
| Crash | The server or its sweep crashes | Exception types, messages with paths, user and host names, URLs, emails, addresses and long tokens or numbers redacted and the length capped, and the mcp-memory frames (file, function, line) |

A failed usage or ranking send is retried at the next idle report.
