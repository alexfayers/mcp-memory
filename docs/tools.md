# Tools

Most tools take a `project` that scopes the data. Each tool's description, which the agent sees, lists its arguments and the allowed entity types, statuses and relation types.

- An entity name starts with its type, like `task/<id>`. The root is `project/<project>`.

Reads sort observations by vote and trim them to the character budget. Each observation has a `content_hash` that other tools accept in place of its text. Deletes are soft: a restore tool brings the item back until a purge.

## Read

| Tool | What it does |
|---|---|
| `search_nodes` | Full-text search, with filters by type, status and time. Hides archived entities unless asked |
| `search_all_projects` | The same search across projects, grouped by project |
| `read_graph` | The newest entities and their relations |
| `get_entity_with_relations` | One entity with its relations and linked entities, filtered by `entityType` and `relationType` |
| `list_metadata` | List projects and their paths, groups or retention |
| `get_project_for_path` | The project whose registered path holds a path. The longest match wins, else null |
| `get_group_members` | Other projects in the same group |

## Write

| Tool | What it does |
|---|---|
| `create_entities` | Create entities with observations. Fails if a name exists. Every type except `project` needs a relation. Each entity may set `provenance` |
| `add_observations` | Append to an entity. Skips duplicates. Takes `provenance` and `triggers` |
| `edit_observation` | Edit one observation by hash, keeping its votes. `oldText`/`newText` edits part of it. Keeps provenance and triggers unless you pass them |
| `delete_observations` | Soft-delete by text or hash. Returns the count and hashes |
| `restore_observations` | Undo `delete_observations`, `trim_observations_to_outcome` or `merge_observations`. Skips a hash that has a live copy. Returns the count and hashes |
| `trim_observations_to_outcome` | Soft-delete every observation except `keep_hashes` (at least one). Returns the count and hashes |
| `merge_observations` | Fold one observation into another in the same entity. The higher vote score stays |
| `create_relations` | Create relations. Skips duplicates, and brings back a deleted one. A relation's optional `target_project` names the project of a target outside the source's project |
| `delete_relation` / `restore_relation` | Soft-delete or restore one relation. Restore fails on a relation that never existed. Both take an optional `target_project` |
| `set_entity_status` | Set or clear a status. A resolved entity left untouched archives itself (`archive_enabled`) |
| `set_entity_links` | Add or remove the http(s) URLs an entity is about, such as an issue or PR. `get_entity_with_relations` lists them. Other reads show only `link_count` |
| `vote` | Vote on an entity or one observation. Votes change ranking but never hide anything |
| `rename_entity` | Rename in place. A new type prefix changes the type |
| `merge_entities` | Fold a duplicate entity into another in the same project. Observations are copied, relations repointed and the higher vote kept. The source is soft-deleted |
| `delete_entity` / `restore_entity` | Soft-delete or restore an entity. Delete refuses while live entities relate to it, or if it would orphan one. Restore leaves items deleted before the entity still deleted |

### Provenance

`provenance` is `user`, `observed` or `inferred`. Reads show it as `from`.

- A stored provenance only rises (`user` > `observed` > `inferred` > none). A duplicate add raises it. Only `edit_observation` can lower it.
- A dream pass cannot set provenance, and cannot delete, trim, merge away or downvote a `user` observation or an entity that holds one. Its writes take a live copy's provenance, never `user`. It cannot create a project root over a deleted entity that holds a `user` observation.
- Orphan GC never removes an entity that holds a `user` observation.
- On first start, the server tags untagged observations from their opening words, once, after a backup. The word list is in [`provenance_backfill.py`](https://github.com/fayers-ai/memory/blob/main/src/mcp_memory/provenance_backfill.py).

### Triggers

A trigger makes the memory hook recall the observations. It is `{kind, value, tool?}`, such as `{"kind": "pattern", "value": "git push.*--force"}`.

| Kind | Value | Effect |
|---|---|---|
| `pattern` | Regex over a tool call's input, optionally for one `tool` | Blocks the first matching call |
| `path` | Repo-relative glob | Shows them on the first read or edit of a matching file |
| `mention` | Regex over the agent's turn text | Shows them after the turn |
| `change` | A commit's `git patch-id --stable` | Shows them before an edit of lines `git blame` gives to that commit |

The server rejects a value over `MAX_TRIGGER_CHARS` ([models.py](https://github.com/fayers-ai/memory/blob/main/src/mcp_memory/models.py)) or a regex that nests quantifiers, as in `(a+)+`. Merges, export and import keep triggers.

## Projects

| Tool | What it does |
|---|---|
| `set_metadata` | Change a project's `paths`, `groups` or `retention` with `add`, `remove` or `values`. A path belongs to one project, and the project of the working directory is the active scope. A `retention` entry is `<setting>=<days>`, and `remove` takes the setting name |
| `move_entity_cross_scope` | Move one entity to another project. Returns its dropped relations as `droppedRelations` |
| `move_project_entities` | Move every entity between projects. Fails on a name in both |
| `delete_project` | Delete an empty project and its paths. Refuses `global` |
