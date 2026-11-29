# Tools

Most tools take a `project` that scopes the data.

- Entity types: `project`, `feature`, `task`, `user-preferences`, `pattern`, `knowledge`. A name starts with its type, like `task/<id>`. The root is `project/<project>`.
- Statuses: `planned`, `in-progress`, `blocked`, `resolved`, `archived`.
- Relation types: `implements`, `depends-on`, `blocks`, `relates-to`, `belongs-to`, `part-of`, `used-by`, `used-in`. Close variants such as `related-to` map to one of these. Others are rejected.

Reads sort observations by vote and trim them to the character budget. Each observation has a `content_hash` that other tools accept in place of its text. Deletes are soft: a restore tool brings the item back until a purge.

## Read

| Tool | What it does |
|---|---|
| `search_nodes` | Full-text search. Matches any term, or all with `match_all=true`. Filters: `entity_type`, `status` (one or a list), `start`/`end` (`30m`, `7d`, `2w`, `3mo` or ISO dates). Hides archived entities unless asked |
| `search_all_projects` | The same search across projects, grouped by project. `projects` narrows it, `expand_groups=true` adds group siblings, `names_only=true` returns names and statuses |
| `read_graph` | The 10 newest entities and their relations |
| `get_entity_with_relations` | One entity with its relations and linked entities, filtered by `entityType` and `relationType` |
| `list_metadata` | `kind`: `projects`, `paths`, `groups` or `retention`. `project` narrows the last three |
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
| `create_relations` | Create relations. Skips duplicates, and brings back a deleted one |
| `delete_relation` / `restore_relation` | Soft-delete or restore one relation. Restore fails on a relation that never existed |
| `set_entity_status` | Set or clear a status. A resolved entity untouched for 56 days archives itself (`MCP_MEMORY_ARCHIVE_ENABLED`) |
| `vote` | Vote a nonzero integer from -3 to 3 on an entity or one observation. Returns the new `vote_score`. Votes change ranking but never hide anything |
| `rename_entity` | Rename in place. A new type prefix changes the type |
| `merge_entities` | Fold a duplicate entity into another in the same project. Observations are copied, relations repointed and the higher vote kept. The source is soft-deleted |
| `delete_entity` / `restore_entity` | Soft-delete or restore an entity. Delete refuses while live entities relate to it, or if it would orphan one. Restore leaves items deleted before the entity still deleted |

### Provenance

`provenance` is `user`, `observed` or `inferred`. Reads show it as `from`.

- A stored provenance only rises (`user` > `observed` > `inferred` > none). A duplicate add raises it. Only `edit_observation` can lower it.
- A dream pass cannot set provenance, and cannot delete, trim, merge away or downvote a `user` observation or an entity that holds one. Its writes take a live copy's provenance, never `user`. It cannot create a project root over a deleted entity that holds a `user` observation.
- Orphan GC never removes an entity that holds a `user` observation.
- On first start, the server tags untagged observations from their opening words, once, after a backup. `INFERRED`, `Inferred`, `UNVERIFIED`, `Likely` and `hypothesis:` give `inferred`. `VERIFIED`, `OBSERVED`, `Verified`, `Source-verified` and `Confirmed` give `observed`. `User ...` and `The user ...` give `user`. The first match wins.

### Triggers

A trigger makes the memory hook recall the observations. It is `{kind, value, tool?}`, such as `{"kind": "pattern", "value": "git push.*--force"}`.

| Kind | Value | Effect |
|---|---|---|
| `pattern` | Regex over a tool call's input, optionally for one `tool` | Blocks the first matching call |
| `path` | Repo-relative glob | Shows them on the first read or edit of a matching file |
| `mention` | Regex over the agent's turn text | Shows them after the turn |
| `change` | A commit's `git patch-id --stable` | Shows them before an edit of lines `git blame` gives to that commit |

A value is at most 200 characters. A regex may not nest quantifiers, as in `(a+)+`. Merges, export and import keep triggers.

## Projects

| Tool | What it does |
|---|---|
| `set_metadata` | Change a project's `paths`, `groups` or `retention` with `add`, `remove` or `values`. A path belongs to one project, and the project of the working directory is the active scope. A `retention` entry is `<setting>=<days>`, and `remove` takes the setting name |
| `move_entity_cross_scope` | Move one entity to another project. Returns its dropped relations as `droppedRelations` |
| `move_project_entities` | Move every entity between projects. Fails on a name in both |
| `delete_project` | Delete an empty project and its paths. Refuses `global` |
