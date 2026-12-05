"""MCPServer exposing the memory knowledge graph as MCP tools."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
import contextlib
import dataclasses
import functools
import inspect
import logging
from typing import TYPE_CHECKING, Annotated, Any, cast

import anyio
from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError, UnexpectedToolError
from mcp.types import CallToolResult, TextContent, Tool, ToolAnnotations
from pydantic import ValidationError, WithJsonSchema
from starlette.middleware.gzip import GZipMiddleware
from starlette.responses import Response
import uvicorn

from . import activity, backup, dream, metrics, provenance_backfill, telemetry, usefulness
from .activity import record_tool
from .api import register_api_routes
from .config import (
    get_backup_enabled,
    get_backup_interval_seconds,
    get_config_path,
    get_db_path,
    get_semantic_enabled,
    get_sweep_interval_seconds,
    resolve_port,
    unread_env_names,
)
from .dedupe import dedupe_read
from .models import (
    MAX_VOTE_MAGNITUDE,
    TRIGGER_ACTIONS,
    VALID_ENTITY_TYPES,
    VALID_PROVENANCES,
    VALID_RELATION_TYPES,
    VALID_STATUSES,
    Entity,
    Relation,
    normalize_relation_type,
)
from .payload import compact_json
from .storage import GraphResult, NodeList, open_writable
from .storage.pure.ranking import ARCHIVE_STALE_DAYS
from .storage.pure.rows import reject_status_observation, strip_redundant_labels
from .storage.repositories.entities import KEEP_USER_TOMBSTONES
from .visualise import register_visualise_routes

if TYPE_CHECKING:
    from collections.abc import Callable

    from starlette.applications import Starlette
    from starlette.requests import Request

    from .storage import Storage

_READ_ONLY_ANNOTATIONS = ToolAnnotations(read_only_hint=True, open_world_hint=False)
_ALWAYS_LOAD_META = {"anthropic/alwaysLoad": True}
logger = logging.getLogger(__name__)


def _observe_call(name: str, arguments: dict[str, Any], result: dict[str, Any]) -> None:
    """Feed one tool call to the activity log, usefulness, metrics and telemetry."""
    try:
        _get_usage().note_call(activity.idle_seconds())
    except Exception:
        logger.exception("Usage telemetry failed")
    record_tool(name, arguments, result)
    usefulness.observe(_get_db(), name, arguments, result)
    metrics.record(_get_db(), name, arguments, result)
    telemetry.note_result(name, result)


_DREAM_PROVENANCE_REFUSAL = "Refused: a dream may not set provenance. Copied observations take it from their source."


def _track[**P](fn: Callable[P, dict[str, Any]]) -> Callable[P, CallToolResult]:
    """Record each tool call's activity and return its result as compact JSON text plus structured content.

    A result carrying an ``error`` is returned as an MCP tool error with that message as its text.
    """

    @functools.wraps(fn)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> CallToolResult:
        token = KEEP_USER_TOMBSTONES.set(dream.is_dream_request(cast("Context | None", kwargs.get("ctx"))))
        try:
            result = fn(*args, **kwargs)
        finally:
            KEEP_USER_TOMBSTONES.reset(token)
        try:
            bound = inspect.signature(fn).bind_partial(*args, **kwargs).arguments
            arguments = {key: value for key, value in bound.items() if not isinstance(value, Context)}
            _observe_call(fn.__name__, arguments, result)
        except Exception:  # ruff: ignore[try-except-pass] - instrumentation must never break a tool call
            pass
        if "error" in result:
            return CallToolResult(content=[TextContent(type="text", text=str(result["error"]))], is_error=True)
        return CallToolResult(content=[TextContent(type="text", text=compact_json(result))], structured_content=result)

    return wrapper


_NULL_SCHEMA: dict[str, str] = {"type": "null"}
_HIDDEN_ARGUMENTS = frozenset({"context_window_id", "context_turn"})


def _prune_schema(node: Any) -> Any:
    """Drop string titles, null-valued defaults and null union branches from a JSON schema."""
    if isinstance(node, list):
        return [_prune_schema(item) for item in node]
    if not isinstance(node, dict):
        return node
    pruned = {
        key: _prune_schema(value)
        for key, value in node.items()
        if key not in _HIDDEN_ARGUMENTS
        and not (key == "title" and isinstance(value, str))
        and not (key == "default" and value is None)
    }
    branches = pruned.get("anyOf")
    if isinstance(branches, list) and _NULL_SCHEMA in branches:
        remaining = [branch for branch in branches if branch != _NULL_SCHEMA]
        del pruned["anyOf"]
        if len(remaining) == 1:
            pruned.update(remaining[0])
        else:
            pruned["anyOf"] = remaining
    return pruned


def _schema_type(schema: dict[str, Any]) -> str:
    """Render a JSON schema node as a short type, e.g. ``string`` or ``[object]``."""
    if schema.get("type") == "array":
        return f"[{_schema_type(schema.get('items', {}))}]"
    if "anyOf" in schema:
        return " | ".join(_schema_type(branch) for branch in schema["anyOf"])
    return str(schema.get("type", "any"))


def _expected_arguments(schema: dict[str, Any]) -> str:
    """List a tool's arguments with their types, marking optional ones with ``?``."""
    required = set(schema.get("required", []))
    return ", ".join(
        f"{name}{'' if name in required else '?'}: {_schema_type(node)}"
        for name, node in schema.get("properties", {}).items()
    )


class _PrunedSchemaMCPServer(MCPServer):
    """MCPServer whose advertised tool input schemas omit tokens the client does not need.

    A call whose arguments fail validation gets the tool's expected arguments appended to its error.
    """

    async def list_tools(self) -> list[Tool]:
        return [
            tool.model_copy(update={"input_schema": _prune_schema(tool.input_schema)})
            for tool in await super().list_tools()
        ]

    async def call_tool(self, name: str, arguments: dict[str, Any], context: Any = None) -> Any:
        try:
            return await super().call_tool(name, arguments, context)
        except ToolError as exc:
            tool = self._tool_manager.get_tool(name)
            if tool is None or isinstance(exc, UnexpectedToolError) or not isinstance(exc.__cause__, ValidationError):
                raise
            schema = _prune_schema(tool.parameters)
            raise ToolError(f"{exc}\nExpected arguments: {_expected_arguments(schema)}") from exc.__cause__


mcp = _PrunedSchemaMCPServer("mcp-memory")

_STRING_SCHEMA = {"type": "string"}


def _object_schema(properties: list[str], required: list[str]) -> dict[str, Any]:
    """Return a JSON schema for an object of string properties."""
    return {"type": "object", "properties": dict.fromkeys(properties, _STRING_SCHEMA), "required": required}


_RELATION_INPUTS = Annotated[
    list[dict[str, str]],
    WithJsonSchema({
        "type": "array",
        "items": _object_schema(["source", "target", "type", "target_project"], ["source", "target", "type"]),
    }),
]
_TRIGGER_INPUTS = Annotated[
    list[dict[str, str]],
    WithJsonSchema({
        "type": "array",
        "items": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "enum": list(TRIGGER_ACTIONS)},
                **dict.fromkeys(["value", "tool"], _STRING_SCHEMA),
            },
            "required": ["kind", "value"],
        },
    }),
]
_ENTITY_INPUTS = Annotated[
    list[dict[str, str | list[str] | list[dict[str, str]] | None]],
    WithJsonSchema({
        "type": "array",
        "items": {
            "type": "object",
            "properties": {
                **dict.fromkeys(["name", "entityType", "status", "location"], _STRING_SCHEMA),
                "observations": {"type": "array", "items": _STRING_SCHEMA},
                "relations": {
                    "type": "array",
                    "items": _object_schema(["target", "type", "target_project"], ["target", "type"]),
                },
                "provenance": {"type": "string", "enum": list(VALID_PROVENANCES)},
            },
            "required": ["name", "entityType", "observations"],
        },
    }),
]

_RELATION_EXEMPT_ENTITY_TYPES = frozenset({"project"})
_LINK_RULES = {
    "task": (
        "implements",
        "feature/",
        (
            "Link a task to the feature it implements with 'implements'. If no feature fits, create one named "
            "for the capability (feature/<project>/<capability>), "
            "in the task's create_entities call when the task is new."
        ),
    ),
    "feature": (
        "part-of",
        "project/",
        ("Link a feature part-of its project: relations:[{target:'project/<project>',type:'part-of'}]."),
    ),
}

# Mirrors audit._RESOLVED_TASK_CEILING and the heavy-dream SKILL.md resolved-task
# size target (1-3 obs).
_RESOLVED_OBS_CEILING = 3

# Tool descriptions
_MAX_OBSERVATION_CHARS_DOC = (
    " Observations are trimmed per entity to a character budget (highest-voted first, omitted count noted); "
    "max_observation_chars: <0 full detail, 0 top observation only, >0 custom budget."
)
_TARGET_MAX_OBSERVATION_CHARS_DOC = (
    " Observations are trimmed per entity to a character budget (highest-voted first, omitted count noted); "
    "max_observation_chars: <0 full detail for the named entity only (related ones keep the default), "
    "0 top observation only, >0 custom budget."
)
_RELATIONS_WIRE_DOC = ' Relations: "source relation-type target" strings, a foreign endpoint as "<project>:<name>".'
CREATE_ENTITIES_DESC = (
    "Create entities with observations in a project. Raises if a name already exists there - use "
    "add_observations. Types: " + ", ".join(sorted(VALID_ENTITY_TYPES)) + ". "
    "A name MUST start with its type prefix (task/<id>, feature/<area>); a 'project' entity MUST be named "
    "exactly 'project/<project>' (one root per scope, auto-created on first write; if misnamed, rename_entity "
    "it, never add a second root). "
    "Name forms: feature/<project>/<area>, task/<TICKET-ID>-<slug> (name an investigation for its ticket, "
    "not its symptom), user-preferences/<alias>-<topic>, pattern/<short-noun>. "
    "Unless entityType is project, pass non-empty relations inline (types: see create_relations) - without "
    "them nothing is created. "
    "Observation wording, provenance and what not to store: see add_observations. "
    "Set `status` via the argument, never a `STATUS:` observation. "
    "Pass `location`, the path the entity is about: a path in another project adds a `scopeWarning`, and the "
    "entity is still saved where you asked. "
    "Do NOT embed a date: the server timestamps each observation."
)
SEARCH_NODES_DESC = (
    "Search a project's entities and relations (FTS5 BM25, weighted by type-aware recency - pattern/knowledge "
    "decay slower than task - and by votes: upvoted rank higher, downvoted sink but stay findable). "
    "A multi-word query matches ANY term, more matches first; match_all=true requires ALL. "
    "Filter by entityType, status (a value or list, OR'd) and/or start/end ('30m', '1h', '7d', '2w', '3mo' "
    "or ISO). Archived entities are hidden unless status asks for them or include_archived=true. "
    "Observations come best-voted first, each with a content_hash for vote, delete_observations and "
    "merge_observations. compact=true omits observations. "
    "Repeats are hashes in `seen` (include_seen=true for text). "
    "A hyphenated term (auth-service) is one token and will not match authservice - use bare "
    "keywords and retry variants before concluding nothing exists." + _MAX_OBSERVATION_CHARS_DOC + _RELATIONS_WIRE_DOC
)
READ_GRAPH_DESC = (
    "Get a project's 10 most recent entities (by creation time) with relations. "
    "compact=true omits observations." + _MAX_OBSERVATION_CHARS_DOC + _RELATIONS_WIRE_DOC
)
CREATE_RELATIONS_DESC = (
    "Create relations between entities in a project, or to another project's via target_project. "
    "Prefer a specific type over relates-to: task implements feature (none fits: create one in the "
    "task's create_entities call), task depends-on task, feature part-of project, pattern used-in project."
)
DELETE_ENTITY_DESC = (
    "Soft-delete an entity with its observations and relations (restore_entity undoes it until a "
    "grace-window purge). Use sparingly for stale, incorrect or misleading memory - prefer marking it deprecated "
    "or a downvote unless it would mislead. Refused while it has live incoming relations or live implements or "
    "depends-on relations - delete or retarget those first, then retry."
)
DELETE_RELATION_DESC = (
    "Soft-delete a wrong or misleading relation, sparingly (restore_relation undoes it until a grace-window purge)."
)
RESTORE_ENTITY_DESC = (
    "Restore a soft-deleted entity (a delete_entity target or merge_entities loser). "
    "Observations and relations deleted separately beforehand stay deleted."
)
RESTORE_OBSERVATIONS_DESC = (
    "Restore soft-deleted observations by content_hash (observationHashes) and/or exact content (observations). "
    "Hashes with a live copy are skipped. Returns the restored count and hashes."
)
RESTORE_RELATION_DESC = "Restore a soft-deleted relation between two live entities. Throws if it never existed."
GET_ENTITY_WITH_RELATIONS_DESC = (
    "Get an entity with all its relations and related entities in a project. "
    "Optionally filter by entityType and/or relationType. The named entity carries its links."
    + _TARGET_MAX_OBSERVATION_CHARS_DOC
    + _RELATIONS_WIRE_DOC
)
SET_ENTITY_LINKS_DESC = (
    "Add or remove the http(s) URLs an entity is about, such as a GitHub issue or PR, and return its links. "
    "Prefer this to a URL in an observation. Other reads than get_entity_with_relations show only link_count."
)
ADD_OBSERVATIONS_DESC = (
    "Append observations to an existing entity (throws if missing), skipping duplicates; returns the added "
    "content hashes. To reorder by usefulness, vote. To replace or contradict an observation, search_nodes "
    "then edit_observation. "
    "One atomic fact per observation, on the entity it concerns - create one rather than "
    "dump onto an unrelated entity. MUST store only what code and git can't show: a decision "
    "and why, gotcha, preference, where something lives, external outcome (merge, deploy). "
    "MUST NOT store: implementation narration ('Added X'), rule or skill duplicates, session logs, global file "
    "paths, ephemeral status, commit SHAs, retired-tool workarounds. Rationale goes in its own observation. "
    "Memory holds the why: for what changed or how it works, read the code and git log/git blame. "
    "Past ~30 observations, extract focused pattern/ entities. "
    "Do NOT embed a date: the server timestamps each observation. "
    "provenance: user (the user said, asked, decided or corrected it), observed (you read or ran it) or "
    "inferred (unchecked). One provenance per call. "
    "triggers ({kind, value, tool?}) make a hook surface the observations: pattern (regex over a tool call's "
    "input JSON, optionally for one tool) blocks the first matching call, path (repo-relative glob) injects on "
    "the first read or edit of a match, mention (regex over your turn text) injects after the turn, change "
    "(a git patch-id --stable) injects before editing lines blamed to it."
)
DELETE_OBSERVATIONS_DESC = (
    "Soft-delete observations by exact content (observations) and/or content_hash (observationHashes - cheaper). "
    "Returns the count and hashes (restore_observations undoes it until a grace-window purge). "
    "Throws if the entity is missing. "
    "Downvote a stale observation instead. Delete only an outright wrong one. To correct one, use edit_observation."
)
EDIT_OBSERVATION_DESC = (
    "Edit one observation in place by content_hash, keeping its votes and timestamp. "
    "Prefer oldText (its single exact match becomes newText); without it, newText "
    "replaces the whole content. Returns the new content_hash. Raises on no match, a repeated oldText match, "
    "or a result duplicating another observation. "
    "Pass provenance only if the origin changes. Passed triggers (see add_observations) replace the observation's."
)
TRIM_OBSERVATIONS_TO_OUTCOME_DESC = (
    "Soft-delete all observations on an entity except keep_hashes (content_hash, non-empty), to trim an "
    "oversized resolved entity to its ask, a decision and why, and any outcome line. Returns the count and "
    "hashes trimmed (restore_observations undoes it until a grace-window purge)."
)
RENAME_ENTITY_DESC = (
    "Rename an entity in place within a project scope, keeping relations and observations. "
    "Fails if new_name exists in the scope or collides across the global/project name-uniqueness boundary. "
    "A different valid type prefix also changes the type; a non-project type needs a relation first."
)
MOVE_ENTITY_CROSS_SCOPE_DESC = (
    "Move one entity to another project scope, keeping its relations. Fails if the target has an entity with "
    "the same name. "
    "Where a found entity's scope does not match its subject, fix it with this tool BEFORE appending to it."
)
SET_ENTITY_STATUS_DESC = (
    f"Set or clear (null) an entity's status: {', '.join(VALID_STATUSES)}. "
    "archived entities are hidden from search_nodes/search_all_projects unless status='archived' or "
    "include_archived=true; archived hides, never deletes - get_entity_with_relations still fetches it. "
    "This is the only correct way to record status; a `STATUS:` observation is wrong. "
    f"Set resolved when the task completes. A resolved entity untouched for {ARCHIVE_STALE_DAYS} days "
    "auto-archives unless it was ever surfaced and used in a search."
)
VOTE_DESC = (
    "Record a usefulness vote as you retrieve a memory: positive if useful, negative if stale or unhelpful. "
    f"Magnitude sets strength: +{MAX_VOTE_MAGNITUDE}/-{MAX_VOTE_MAGNITUDE} for a direct "
    "user instruction, +1/-1 otherwise, in one call, not a loop. "
    "Omit observation and observationHash to vote on the entity, or pass exactly one (observationHash, from "
    "read output, saves tokens) to vote on that observation. Votes nudge ranking (unhelpful memories "
    "sink but stay findable) without changing content or updated_at - a light alternative to "
    "delete_entity/delete_observations for memory not wrong enough to remove. "
    f"vote: a nonzero integer from -{MAX_VOTE_MAGNITUDE} to {MAX_VOTE_MAGNITUDE}; returns the new net vote_score. "
    "Prefer a downvote over deleting an entity. "
    "Show vote_score to the user as stars (e.g. \u26053), not the raw number."
)
GET_PROJECT_FOR_PATH_DESC = "Return the project whose registered path contains the path (longest match wins), or null."
GET_GROUP_MEMBERS_DESC = "Return the other projects sharing a group with the project, or an empty list."
LIST_METADATA_DESC = (
    "List registry metadata. kind='projects': every project name (project is ignored). "
    "kind='paths', 'groups' or 'retention': omit project for all (project, path), (project, group) or "
    "(project, setting, days) rows, or pass project for just its own. "
    "Returns an error listing valid kinds ('projects', 'paths', 'groups', 'retention') if kind is invalid."
)
SET_METADATA_DESC = (
    "Change a project's registry metadata. Prefer add/remove (remove applies first); values "
    "replaces the whole list and cannot be combined with them. "
    "kind='paths' registers filesystem paths (a working directory under one makes that project the active "
    "memory scope; a path belongs to one project) and returns the project's paths. "
    "kind='groups' registers its groups (e.g. sibling repos, resolved via get_group_members) and returns its "
    "group members. kind='retention' sets '<setting>=<days>' entries (purge_grace, surfaced_retention, "
    "orphan_gc; negative days means never; remove takes setting names). "
    "Auto-creates the project's root entity for paths and groups if needed. "
    "Returns an error listing valid kinds ('paths', 'groups', 'retention') if kind is invalid."
)
DELETE_PROJECT_DESC = (
    "Delete an empty project and its registered paths. "
    "Refuses 'global' or any project with entities - delete those first."
)
MOVE_PROJECT_ENTITIES_DESC = (
    "Move all entities (with observations and relations) from one project scope into another, e.g. to fold a "
    "mis-scoped folder-name project into its real one. Fails if any entity name exists in both."
)
MERGE_ENTITIES_DESC = (
    "Fold a duplicate entity (source) into its canonical twin (target) in one project: observations copied "
    "(deduped, keeping votes), relations repointed (self-loops and duplicates dropped), the target keeps the "
    "higher vote score, the source is SOFT-DELETED (restore_entity undoes it until a grace-window purge). "
    "Both must exist in the project."
)
MERGE_OBSERVATIONS_DESC = (
    "Fold a duplicate observation (source) into another (target) WITHIN THE SAME ENTITY, by content_hash. "
    "The target keeps the higher vote score and its own timestamp. The source is soft-deleted and its hash "
    "returned (restore_observations undoes it until a grace-window purge, without lowering the target's "
    "vote score). Raises if either hash matches no observation or the hashes are equal. "
    "Only for genuine duplicates: for a merely more useful one, use `vote`."
)

SEARCH_ALL_PROJECTS_DESC = (
    "Search ALL projects in one call, with search_nodes's query, ranking, "
    "filter, compact and archived semantics. Results are grouped by project. "
    "projects narrows the scan. expand_groups=true also unions each named project's group siblings "
    "(via get_group_members) and requires projects. "
    'names_only=true returns just "name status" strings per project.' + _MAX_OBSERVATION_CHARS_DOC + _RELATIONS_WIRE_DOC
)

_db: Storage | None = None


def _get_db() -> Storage:
    """Lazily initialise and return the database manager."""
    global _db  # ruff: ignore[global-statement]
    if _db is None:
        _db = open_writable(get_db_path())
    return _db


@functools.cache
def _embedder() -> Callable[[list[str]], list[list[float]]]:
    from .semantic import fastembed_embedder  # ruff: ignore[import-outside-top-level] - optional extra

    return fastembed_embedder()


def _semantic_order(db: Storage, project: str, query: str, limit: int) -> list[str] | None:
    """Return the blended lexical and dense ranking, or None to keep plain lexical search."""
    if not get_semantic_enabled():
        return None
    try:
        from .semantic import DEFAULT_MODEL, fused_names  # ruff: ignore[import-outside-top-level] - optional extra

        names = fused_names(db, _embedder(), DEFAULT_MODEL, project, query, limit=limit)
    except (ImportError, SystemExit):
        return None
    return names or None


_GLOBAL_PROJECT = "global"


def _ensure_project_root(db: Storage, project: str) -> None:
    """Auto-create a project/<name> root entity if it doesn't exist yet."""
    if project == _GLOBAL_PROJECT:
        return
    root_name = f"project/{project}"
    with db.transaction():
        try:
            db.reads.get_entity(project, root_name)
        except ValueError:
            entity: dict[str, object] = {
                "name": root_name,
                "entityType": "project",
                "observations": [f"Root entity for {project}"],
            }
            db.entities.create(project, [entity])


register_visualise_routes(mcp, _get_db)
register_api_routes(mcp, _get_db)


# Transitional: surfaces legacy relation types that predate the canonical
# vocabulary so the agent recreates them. Remove once all memory DBs conform
# (tracked by task/remove-relation-type-warning).
def _wire_relations(relations: list[Relation]) -> list[str]:
    """Render relations as "source relation-type target" strings, an endpoint in another scope as "<project>:<name>".

    Repeating the source/target/relation_type keys per relation costs roughly a third of
    a read response for no added meaning. No entity name or relation type contains a space.
    """
    return [f"{source} {rel.relation_type} {target}" for rel in relations for source, target in [rel.labels()]]


def _wire_entity(entity: Entity) -> dict[str, object]:
    """Render an entity, dropping fields whose value carries no information.

    A default vote score, absent status or empty content hash cost tokens on every entity in
    every read without telling the reader anything, so they are omitted rather than sent.
    """
    entity_date = entity.created_at[:10] if entity.created_at else None
    wired: dict[str, object] = {"name": entity.name}
    if entity.observations:
        wired["observations"] = [
            {"content": obs.content}
            | ({"content_hash": obs.content_hash} if obs.content_hash else {})
            | ({"vote_score": obs.vote_score} if obs.vote_score else {})
            | ({"from": obs.provenance} if obs.provenance else {})
            | ({"at": obs.created_at[:10]} if obs.created_at and obs.created_at[:10] != entity_date else {})
            for obs in entity.observations
        ]
    if entity.observations_omitted:
        wired["omitted"] = entity.observations_omitted
    for field in ("status", "project_name"):
        value = getattr(entity, field)
        if value is not None:
            wired[field] = value
    if entity_date:
        wired["created_at"] = entity_date
    if entity.updated_at and entity.updated_at[:10] != entity_date:
        wired["updated_at"] = entity.updated_at[:10]
    if entity.vote_score:
        wired["vote_score"] = entity.vote_score
    if entity.links:
        wired["links"] = entity.links
    elif entity.link_count:
        wired["link_count"] = entity.link_count
    return wired


def _wire_entities(value: object) -> object:
    """Render a list of entities sparsely, leaving anything else untouched."""
    if isinstance(value, list):
        return [_wire_entity(item) if isinstance(item, Entity) else item for item in value]
    return _wire_entity(value) if isinstance(value, Entity) else value


def _wire_in_place(container: dict[str, object]) -> None:
    """Encode whichever entity and relation shapes a read result carries, in place."""
    if isinstance(container.get("relations"), list):
        container["relations"] = _wire_relations(container["relations"])  # type: ignore[arg-type]
    for key in ("entity", "entities", "relatedEntities"):
        if key in container:
            container[key] = _wire_entities(container[key])


def _prepare_read_result(
    result: Mapping[str, object],
    relations: list[Relation] | None = None,
) -> dict[str, object]:
    """Render a read result for the wire: encode entities and relations, flag legacy types.

    Args:
        result: The read result to prepare.
        relations: Relations to inspect when the result does not carry them at the top level.
    """
    output: dict[str, object] = dict(result)
    if "error" in output:
        return output
    if relations is None:
        relations = output.get("relations")  # type: ignore[assignment]
    _wire_in_place(output)
    groups = output.get("results")
    if isinstance(groups, dict):
        for group in groups.values():
            if isinstance(group, dict):
                _wire_in_place(group)
    if not isinstance(relations, list):
        return output
    offenders = sorted({
        rel.relation_type
        for rel in relations
        if isinstance(rel, Relation) and rel.relation_type not in VALID_RELATION_TYPES
    })
    if offenders:
        output["relationTypeWarnings"] = offenders
    return output


def _validate_relation_type(raw: str) -> str:
    """Normalize a relation type and enforce the canonical vocabulary."""
    relation_type = normalize_relation_type(raw)
    if relation_type not in VALID_RELATION_TYPES:
        raise ValueError(
            f"Invalid relation type '{raw}' (normalized to '{relation_type}'). "
            f"Valid types: {sorted(VALID_RELATION_TYPES)}"
        )
    return relation_type


def _relation_from_dict(rel: dict[str, str], default_source: str | None = None) -> Relation:
    """Build a Relation from tool input, accepting 'relation_type' for 'type' and a default source."""
    source = rel.get("source", default_source)
    target = rel.get("target")
    raw_type = rel.get("type", rel.get("relation_type"))
    if source is None or target is None or raw_type is None:
        expected = "source, target, type" if default_source is None else "target, type"
        raise ValueError(f"Relation needs keys {expected}, got keys {', '.join(sorted(rel)) or 'none'}.")
    target_project = rel.get("target_project")
    return Relation(
        source=str(source),
        target=str(target),
        relation_type=_validate_relation_type(str(raw_type)),
        target_project=None if target_project is None else str(target_project),
    )


def _reject_status_observations(observations: list[str] | None, provenance: str | None) -> None:
    """Raise if any observation text starts with ``status:``, since status has its own field."""
    if not isinstance(observations, list):
        return
    for text in observations:
        if isinstance(text, str):
            reject_status_observation(strip_redundant_labels(text, provenance)[0])


def _validate_entity_type_and_name(project: str, entity_type: object, name: str) -> None:
    """Enforce entity-type validity and the type-prefix naming convention.

    Names must start with their type prefix (e.g. ``task/``), and a ``project`` entity
    must be named exactly ``project/<project>`` so each scope keeps a single root.
    """
    if not isinstance(entity_type, str) or not entity_type:
        raise ValueError(f"Entity type must be a non-empty string, got: {entity_type!r}")
    if entity_type not in VALID_ENTITY_TYPES:
        raise ValueError(f"Invalid entity type '{entity_type}'. Valid types: {sorted(VALID_ENTITY_TYPES)}")
    if not name.startswith(f"{entity_type}/"):
        raise ValueError(
            f"Entity name '{name}' must start with '{entity_type}/' (convention: <entityType>/<identifier>)."
        )
    if entity_type == "project" and name != f"project/{project}":
        raise ValueError(
            f"A 'project' entity must be named 'project/{project}' for scope '{project}', "
            f"got '{name}'. Use task/, feature/, etc. for work items."
        )


def _validate_and_extract_relations(
    project: str,
    entities: list[dict[str, str | list[str] | list[dict[str, str]] | None]],
) -> list[Relation]:
    """Validate entity types and names, and extract inline relations."""
    all_relations: list[Relation] = []
    for entity_data in entities:
        entity_type = entity_data.get("entityType", "")
        name = str(entity_data.get("name", ""))
        relations_raw = entity_data.get("relations")

        _validate_entity_type_and_name(project, entity_type, name)

        if entity_type not in _RELATION_EXEMPT_ENTITY_TYPES:
            if not relations_raw or not isinstance(relations_raw, list):
                link_hint = f" {_LINK_RULES[str(entity_type)][2]}" if str(entity_type) in _LINK_RULES else ""
                raise ValueError(
                    f"Entity type '{entity_type}' requires at least one relation. "
                    f"Only {sorted(_RELATION_EXEMPT_ENTITY_TYPES)} are exempt. "
                    "Pass relations inline in this call; create_relations afterwards cannot "
                    f"fix it because the entity is not created.{link_hint}"
                )

        if isinstance(relations_raw, list):
            for rel in relations_raw:
                if isinstance(rel, dict):
                    all_relations.append(_relation_from_dict(rel, name))
    return all_relations


def _link_note(project: str, names: list[str]) -> dict[str, str]:
    """Return a non-blocking hint naming tasks without an implements feature and features without a part-of project."""
    unlinked: dict[str, list[str]] = {}
    for name in dict.fromkeys(names):
        kind = name.partition("/")[0]
        if kind not in _LINK_RULES:
            continue
        relation_type, target_prefix, _ = _LINK_RULES[kind]
        relations = _get_db().reads.get_entity_with_relations(project, name, compact=True)["relations"]
        if not any(
            rel.source == name and rel.relation_type == relation_type and rel.target.startswith(target_prefix)
            for rel in relations
        ):
            unlinked.setdefault(kind, []).append(name)
    if not unlinked:
        return {}
    return {"linkHint": " ".join(f"{', '.join(found)}: {_LINK_RULES[kind][2]}" for kind, found in unlinked.items())}


def _scope_note(project: str, entities: _ENTITY_INPUTS) -> dict[str, str]:
    """Return a non-blocking warning naming entities whose location belongs to another project's registered path."""
    mismatches = [
        f"{entity_data.get('name')} (location in '{owner}')"
        for entity_data in entities
        if isinstance(location := entity_data.get("location"), str)
        and (owner := _get_db().projects.get_project_for_path(location)) not in {None, project}
    ]
    if not mismatches:
        return {}
    return {"scopeWarning": f"Written to '{project}', but: {', '.join(mismatches)}. Check the scope."}


def _create_entities(
    project: str, entities: list[dict[str, str | list[str] | list[dict[str, str]] | None]]
) -> dict[str, str]:
    """Validate relations, guard cross-scope duplicates, then create the entities and their relations."""
    for entity_data in entities:
        _reject_status_observations(
            cast("list[str] | None", entity_data.get("observations")), cast("str | None", entity_data.get("provenance"))
        )
    db = _get_db()
    _ensure_project_root(db, project)
    all_relations = _validate_and_extract_relations(project, entities)

    for entity_data in entities:
        name = str(entity_data.get("name", ""))
        if project == _GLOBAL_PROJECT:
            conflict = db.entities.exists_outside(name, _GLOBAL_PROJECT)
            if conflict:
                raise ValueError(
                    f"Entity '{name}' already exists in project '{conflict}'. Cannot duplicate in global scope."
                )
        elif db.entities.exists_in(name, _GLOBAL_PROJECT):
            raise ValueError(
                f"Entity '{name}' already exists in global scope. Cannot duplicate in project '{project}'."
            )

    with db.transaction():
        db.entities.create(project, entities)  # type: ignore[arg-type]

        if all_relations:
            db.relations.create(project, all_relations)

    names = [str(entity_data.get("name", "")) for entity_data in entities]
    return {
        "message": f"Created {len(entities)} entities in project '{project}'.",
        **_link_note(project, names),
        **_scope_note(project, entities),
    }


def _create_dream_entities(project: str, entities: _ENTITY_INPUTS) -> dict[str, str]:
    """Create a dream's entities, refusing its provenance and giving its copies their source's provenance."""
    if any(e.get("provenance") is not None for e in entities):
        raise ValueError(_DREAM_PROVENANCE_REFUSAL)
    db = _get_db()
    with db.transaction():
        result = _create_entities(project, entities)
        for e in entities:
            db.observations.inherit_provenance(project, str(e["name"]), cast("list[str]", e.get("observations") or []))
    return result


@mcp.tool(
    description=CREATE_ENTITIES_DESC,
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False
    ),
    title="Create entities",
    meta=_ALWAYS_LOAD_META,
)
@_track
def create_entities(
    project: str,
    entities: _ENTITY_INPUTS,
    ctx: Context | None = None,
) -> dict[str, str]:
    """Create entities, enforcing relation requirements; a dream's copies take provenance from their source."""
    try:
        if not dream.is_dream_request(ctx):
            return _create_entities(project, entities)
        return _create_dream_entities(project, entities)
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    description=SEARCH_NODES_DESC,
    annotations=_READ_ONLY_ANNOTATIONS,
    title="Search memory",
    meta=_ALWAYS_LOAD_META,
)
@_track
def search_nodes(
    project: str,
    query: str,
    *,
    limit: int = 10,
    entityType: str | None = None,
    status: str | list[str] | None = None,
    start: str | None = None,
    end: str | None = None,
    compact: bool = False,
    match_all: bool = False,
    max_observation_chars: int | None = None,
    include_archived: bool = False,
    include_seen: bool = False,
    context_window_id: str | None = None,
    context_turn: int | None = None,
) -> dict[str, object]:
    """Search entities using FTS5 full-text search with recency-weighted BM25 ranking."""
    try:
        db = _get_db()
        ordered_names = (
            None
            if entityType or status or start or end or include_archived
            else _semantic_order(db, project, query, limit)
        )
        result = db.reads.search(
            project,
            query,
            ordered_names=ordered_names,
            limit=limit,
            entity_type=entityType,
            status=status,  # type: ignore[arg-type]
            start=start,
            end=end,
            compact=compact,
            match_all=match_all,
            max_observation_chars=max_observation_chars,
            include_archived=include_archived,
        )
        return dedupe_read(_prepare_read_result(result), context_window_id, context_turn, include_seen=include_seen)
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    description=READ_GRAPH_DESC,
    annotations=_READ_ONLY_ANNOTATIONS,
    title="Read graph",
    meta=_ALWAYS_LOAD_META,
)
@_track
def read_graph(
    project: str,
    status: str | None = None,
    compact: bool = False,
    max_observation_chars: int | None = None,
    *,
    include_seen: bool = False,
    context_window_id: str | None = None,
    context_turn: int | None = None,
) -> dict[str, object]:
    """Return the most recent entities and their relations for a project."""
    try:
        db = _get_db()
        result: NodeList = db.reads.recent(
            project,
            status=status,  # type: ignore[arg-type]
            compact=compact,
            max_observation_chars=max_observation_chars,
        )
        return dedupe_read(_prepare_read_result(result), context_window_id, context_turn, include_seen=include_seen)
    except Exception as e:
        return {"error": str(e)}


def _list_metadata(kind: str, project: str | None) -> dict[str, object]:
    """Look up registry metadata (projects, paths, or groups) for the given kind and scope."""
    db = _get_db()
    result: dict[str, object]
    if kind == "projects":
        result = {"projects": db.projects.names()}
    elif kind == "paths" and project is None:
        result = {"mappings": [{"project": n, "path": p} for n, p in db.projects.paths()]}
    elif kind == "paths" and project is not None:
        result = {"paths": db.projects.paths_for(project)}
    elif kind == "groups" and project is None:
        result = {"mappings": [{"project": n, "group": g} for n, g in db.projects.groups()]}
    elif kind == "groups" and project is not None:
        result = {"mappings": [{"project": n, "group": g} for n, g in db.projects.groups(project)]}
    elif kind == "retention" and project is None:
        result = {"mappings": [{"project": n, "setting": s, "days": d} for n, s, d in db.projects.retention()]}
    elif kind == "retention" and project is not None:
        result = {"retention": {s: d for _, s, d in db.projects.retention(project)}}
    else:
        result = {"error": f"Invalid kind '{kind}'. Must be one of: projects, paths, groups, retention."}
    return result


@mcp.tool(description=LIST_METADATA_DESC, annotations=_READ_ONLY_ANNOTATIONS, title="List metadata")
@_track
def list_metadata(kind: str, project: str | None = None) -> dict[str, object]:
    """List registry metadata (projects, paths, or groups)."""
    try:
        return _list_metadata(kind, project)
    except Exception as e:
        return {"error": str(e)}


def _change_list(
    values: list[str] | None,
    add: list[str] | None,
    remove: list[str] | None,
    replace: Callable[[list[str]], object],
    update: Callable[[list[str], list[str]], object],
) -> None:
    """Replace a registry list with values, or add and remove entries when either is non-empty."""
    if values is not None:
        replace(values)
    elif add or remove:
        update(add or [], remove or [])


def _set_metadata(
    project: str, kind: str, values: list[str] | None, add: list[str] | None, remove: list[str] | None
) -> dict[str, object]:
    """Replace or incrementally change registry metadata (paths or groups) for a project scope."""
    if values is not None and (add is not None or remove is not None):
        raise ValueError("Pass values to replace, or add/remove to change entries - not both.")
    if values is None and add is None and remove is None:
        raise ValueError("Provide values, add, or remove.")
    db = _get_db()
    if kind == "paths":
        _ensure_project_root(db, project)
        _change_list(
            values,
            add,
            remove,
            functools.partial(db.projects.set_paths, project),
            functools.partial(db.projects.update_paths, project),
        )
        return {"project": project, "paths": db.projects.paths_for(project)}
    if kind == "groups":
        _ensure_project_root(db, project)
        _change_list(
            values,
            add,
            remove,
            functools.partial(db.projects.set_groups, project),
            functools.partial(db.projects.update_groups, project),
        )
        return {"project": project, "members": db.projects.group_members(project)}
    if kind == "retention":
        if values is not None:
            db.projects.set_retention(project, values)
        else:
            db.projects.update_retention(project, add or [], remove or [])
        return {"project": project, "retention": {s: d for _, s, d in db.projects.retention(project)}}
    return {"error": f"Invalid kind '{kind}'. Must be one of: paths, groups, retention."}


@mcp.tool(
    description=SET_METADATA_DESC,
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=True, idempotent_hint=True, open_world_hint=False
    ),
    title="Set project metadata",
)
@_track
def set_metadata(
    project: str,
    kind: str,
    values: list[str] | None = None,
    add: list[str] | None = None,
    remove: list[str] | None = None,
) -> dict[str, object]:
    """Replace or incrementally change registry metadata (paths or groups) for a project."""
    try:
        return _set_metadata(project, kind, values, add, remove)
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    description=GET_PROJECT_FOR_PATH_DESC,
    annotations=_READ_ONLY_ANNOTATIONS,
    title="Resolve project for path",
)
@_track
def get_project_for_path(path: str) -> dict[str, object]:
    """Return the project associated with a filesystem path, or null."""
    try:
        db = _get_db()
        return {"project": db.projects.get_project_for_path(path)}
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    description=GET_GROUP_MEMBERS_DESC,
    annotations=_READ_ONLY_ANNOTATIONS,
    title="Get group members",
)
@_track
def get_group_members(project: str) -> dict[str, object]:
    """Return the other projects sharing a group with the given project."""
    try:
        db = _get_db()
        return {"members": db.projects.group_members(project)}
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    description=MOVE_PROJECT_ENTITIES_DESC,
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=True, idempotent_hint=True, open_world_hint=False
    ),
    title="Move project entities",
)
@_track
def move_project_entities(source: str, target: str) -> dict[str, object]:
    """Move all entities from one project scope into another."""
    try:
        db = _get_db()
        moved = db.projects.move_entities(source, target)
        return {"message": f"Moved {moved} entities from '{source}' to '{target}'.", "moved": moved}
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    description=MERGE_ENTITIES_DESC,
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=True, idempotent_hint=True, open_world_hint=False
    ),
    title="Merge entities",
)
@_track
def merge_entities(project: str, source: str, target: str, ctx: Context | None = None) -> dict[str, object]:
    """Fold a duplicate entity into its canonical twin, then soft-delete the source."""
    try:
        db = _get_db()
        if dream.is_dream_request(ctx):
            db.observations.refuse_user_loss(project, source)
        result = db.entities.merge(project, source, target)
        return {
            "message": f"Merged '{source}' into '{target}' in project '{project}'.",
            **result,
        }
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    description=MERGE_OBSERVATIONS_DESC,
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=True, idempotent_hint=True, open_world_hint=False
    ),
    title="Merge observations",
)
@_track
def merge_observations(
    project: str, entityName: str, sourceHash: str, targetHash: str, ctx: Context | None = None
) -> dict[str, object]:
    """Fold one observation into another within an entity; a dream may not merge away a user observation."""
    try:
        db = _get_db()
        if dream.is_dream_request(ctx):
            db.observations.refuse_user_loss(project, entityName, [sourceHash])
        result = db.observations.merge(project, entityName, sourceHash, targetHash)
        return {
            "message": f"Merged observation into target in '{entityName}'.",
            **result,
        }
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    description=DELETE_PROJECT_DESC,
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=True, idempotent_hint=True, open_world_hint=False
    ),
    title="Delete project",
)
@_track
def delete_project(project: str) -> dict[str, str]:
    """Delete an empty project and its registered paths."""
    try:
        db = _get_db()
        db.projects.delete(project)
        return {"message": f"Deleted project '{project}'."}
    except Exception as e:
        return {"error": str(e)}


def _resolve_projects(db: Storage, projects: list[str], expand_groups: bool) -> list[str]:
    """Union each seed project with its group siblings when expand_groups is set."""
    resolved = list(projects)
    if expand_groups:
        for seed in projects:
            for member in db.projects.group_members(seed):
                if member not in resolved:
                    resolved.append(member)
    return resolved


def _search_all_projects(
    query: str,
    *,
    limit: int,
    entity_type: str | None,
    status: str | list[str] | None,
    start: str | None,
    end: str | None,
    compact: bool,
    match_all: bool,
    max_observation_chars: int | None,
    projects: list[str] | None,
    expand_groups: bool,
    include_archived: bool,
    names_only: bool,
) -> dict[str, object]:
    """Search across projects and group the hits by the project each entity belongs to."""
    if expand_groups and projects is None:
        return {"error": "expand_groups requires projects"}
    db = _get_db()
    resolved_projects = _resolve_projects(db, projects, expand_groups) if projects else None
    result = db.reads.search(
        resolved_projects,
        query,
        limit=limit,
        entity_type=entity_type,
        status=status,  # type: ignore[arg-type]
        start=start,
        end=end,
        compact=compact or names_only,
        match_all=match_all,
        max_observation_chars=max_observation_chars,
        include_archived=include_archived,
        include_relations=not names_only,
    )

    if names_only:
        names_by_project: dict[str, list[str]] = {}
        for entity in result["entities"]:
            names_by_project.setdefault(entity.project_name or "unknown", []).append(
                f"{entity.name} {entity.status}" if entity.status else entity.name
            )
        return {"results": names_by_project}

    grouped: dict[str, dict[str, list[object]]] = {}
    for entity in result["entities"]:
        group = grouped.setdefault(entity.project_name or "unknown", {"entities": [], "relations": []})
        group["entities"].append(dataclasses.replace(entity, project_name=None))
    for owner, relations in result.get("relations_by_project", {}).items():
        for rel in relations:
            if owner in grouped:
                grouped[owner]["relations"].append(rel)
            elif rel.target_project in grouped:
                rescoped = dataclasses.replace(rel, source_project=owner, target_project=None)
                grouped[rel.target_project]["relations"].append(rescoped)

    return _prepare_read_result({"results": grouped}, result["relations"])


@mcp.tool(
    description=SEARCH_ALL_PROJECTS_DESC,
    annotations=_READ_ONLY_ANNOTATIONS,
    title="Search all projects",
)
@_track
def search_all_projects(
    query: str,
    *,
    limit: int = 50,
    entityType: str | None = None,
    status: str | list[str] | None = None,
    start: str | None = None,
    end: str | None = None,
    compact: bool = False,
    match_all: bool = False,
    max_observation_chars: int | None = None,
    projects: list[str] | None = None,
    expand_groups: bool = False,
    include_archived: bool = False,
    names_only: bool = False,
    include_seen: bool = False,
    context_window_id: str | None = None,
    context_turn: int | None = None,
) -> dict[str, object]:
    """Search entities across all projects, returning results grouped by project."""
    try:
        result = _search_all_projects(
            query,
            limit=limit,
            entity_type=entityType,
            status=status,
            start=start,
            end=end,
            compact=compact,
            match_all=match_all,
            max_observation_chars=max_observation_chars,
            projects=projects,
            expand_groups=expand_groups,
            include_archived=include_archived,
            names_only=names_only,
        )
        return dedupe_read(result, context_window_id, context_turn, include_seen=include_seen)
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    description=CREATE_RELATIONS_DESC,
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False
    ),
    title="Create relations",
)
@_track
def create_relations(
    project: str,
    relations: _RELATION_INPUTS,
) -> dict[str, str]:
    """Create relations between entities in a project."""
    try:
        db = _get_db()
        relation_objects = [_relation_from_dict(rel) for rel in relations]
        db.relations.create(project, relation_objects)
        return {
            "message": f"Created {len(relation_objects)} relations in project '{project}'.",
            **_link_note(project, [rel.source for rel in relation_objects]),
        }
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    description=DELETE_ENTITY_DESC,
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=True, idempotent_hint=True, open_world_hint=False
    ),
    title="Delete entity",
)
@_track
def delete_entity(
    project: str,
    name: str,
    ctx: Context | None = None,
) -> dict[str, str]:
    """Soft-delete an entity, hiding it and its observations and relations.

    Refused while the entity has live incoming relations or live implements or depends-on relations,
    and for a dream while it holds a user observation.
    """
    try:
        db = _get_db()
        if dream.is_dream_request(ctx):
            db.observations.refuse_user_loss(project, name)
        db.entities.delete(project, name)
        return {"message": f"Deleted entity '{name}' from project '{project}'."}
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    description=RESTORE_ENTITY_DESC,
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False
    ),
    title="Restore deleted entity",
)
@_track
def restore_entity(
    project: str,
    name: str,
) -> dict[str, str]:
    """Restore a soft-deleted entity, making it visible to reads again."""
    try:
        db = _get_db()
        db.entities.restore(project, name)
        return {"message": f"Restored entity '{name}' in project '{project}'."}
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    description=RESTORE_OBSERVATIONS_DESC,
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False
    ),
    title="Restore deleted observations",
)
@_track
def restore_observations(
    project: str,
    entityName: str,
    observationHashes: list[str] | None = None,
    observations: list[str] | None = None,
) -> dict[str, str | int | list[str]]:
    """Restore soft-deleted observations by content_hash and/or exact content."""
    try:
        db = _get_db()
        hashes = db.observations.restore(project, entityName, observations=observations, hashes=observationHashes)
        return {
            "message": f"Restored {len(hashes)} observations on '{entityName}'.",
            "count": len(hashes),
            "hashes": hashes,
        }
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    description=RESTORE_RELATION_DESC,
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False
    ),
    title="Restore deleted relation",
)
@_track
def restore_relation(
    project: str,
    source: str,
    target: str,
    type: str,
    target_project: str | None = None,
) -> dict[str, str]:
    """Restore a soft-deleted relation between two entities."""
    try:
        db = _get_db()
        db.relations.restore(project, source, target, type, target_project=target_project)
        return {"message": f"Restored relation '{source}' -> '{target}' ({type}) in project '{project}'."}
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    description=DELETE_RELATION_DESC,
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=True, idempotent_hint=True, open_world_hint=False
    ),
    title="Delete relation",
)
@_track
def delete_relation(
    project: str,
    source: str,
    target: str,
    type: str,
    target_project: str | None = None,
) -> dict[str, str]:
    """Soft-delete a specific relation between two entities."""
    try:
        db = _get_db()
        db.relations.delete(project, source, target, type, target_project=target_project)
        return {
            "message": (f"Deleted relation '{source}' -> '{target}' ({type}) from project '{project}'."),
        }
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    description=GET_ENTITY_WITH_RELATIONS_DESC,
    annotations=_READ_ONLY_ANNOTATIONS,
    title="Get entity",
)
@_track
def get_entity_with_relations(
    project: str,
    name: str,
    *,
    entityType: str | None = None,
    relationType: str | None = None,
    compact: bool = False,
    max_observation_chars: int | None = None,
    include_seen: bool = False,
    context_window_id: str | None = None,
    context_turn: int | None = None,
) -> dict[str, object]:
    """Get an entity with all its relations and related entities, optionally filtered."""
    try:
        db = _get_db()
        result: GraphResult = db.reads.get_entity_with_relations(
            project,
            name,
            entity_type=entityType,
            relation_type=relationType,
            compact=compact,
            max_observation_chars=max_observation_chars,
        )
        return dedupe_read(
            _prepare_read_result(result),
            context_window_id,
            context_turn,
            include_seen=include_seen,
            full_keys=("entity",),
        )
    except Exception as e:
        return {"error": str(e)}


def _add_observations(
    project: str,
    entity_name: str,
    observations: list[str],
    provenance: str | None,
    is_dream: bool,
    *,
    triggers: list[dict[str, str]] | None,
) -> list[str]:
    """Add observations, refusing a dream's provenance and giving its copies their source's provenance."""
    db = _get_db()
    if is_dream and provenance is not None:
        raise ValueError(_DREAM_PROVENANCE_REFUSAL)
    with db.transaction():
        hashes = db.observations.add(project, entity_name, observations, provenance, triggers=triggers)
        if is_dream:
            db.observations.inherit_provenance(project, entity_name, observations)
    return hashes


@mcp.tool(
    description=ADD_OBSERVATIONS_DESC,
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False
    ),
    title="Add observations",
    meta=_ALWAYS_LOAD_META,
)
@_track
def add_observations(
    project: str,
    entityName: str,
    observations: list[str],
    provenance: str | None = None,
    *,
    triggers: _TRIGGER_INPUTS | None = None,
    ctx: Context | None = None,
) -> dict[str, object]:
    """Append deduplicated observations to an existing entity; a dream's copies take provenance from their source."""
    try:
        _reject_status_observations(observations, provenance)
        hashes = _add_observations(
            project, entityName, observations, provenance, dream.is_dream_request(ctx), triggers=triggers
        )
        return {
            "message": f"Added {len(hashes)} observations to '{entityName}'.",
            "count": len(hashes),
            "hashes": hashes,
        }
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    description=DELETE_OBSERVATIONS_DESC,
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=True, idempotent_hint=True, open_world_hint=False
    ),
    title="Delete observations",
)
@_track
def delete_observations(
    project: str,
    entityName: str,
    observations: list[str] | None = None,
    observationHashes: list[str] | None = None,
    ctx: Context | None = None,
) -> dict[str, str | int | list[str]]:
    """Soft-delete observations by exact content match and/or by content_hash; a dream may not delete user ones."""
    try:
        db = _get_db()
        if dream.is_dream_request(ctx):
            db.observations.refuse_user_loss(project, entityName, observationHashes or (), observations or ())
        hashes = db.observations.delete(project, entityName, observations=observations, hashes=observationHashes)
        return {
            "message": f"Deleted {len(hashes)} observations from '{entityName}'.",
            "count": len(hashes),
            "hashes": hashes,
        }
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    description=EDIT_OBSERVATION_DESC,
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=True, idempotent_hint=True, open_world_hint=False
    ),
    title="Edit observation",
)
@_track
def edit_observation(
    project: str,
    entityName: str,
    observationHash: str,
    newText: str,
    oldText: str | None = None,
    *,
    provenance: str | None = None,
    triggers: _TRIGGER_INPUTS | None = None,
) -> dict[str, object]:
    """Edit one observation in place, addressed by content_hash."""
    try:
        db = _get_db()
        new_hash = db.observations.edit(
            project, entityName, observationHash, newText, oldText, provenance=provenance, triggers=triggers
        )
        return {"message": f"Edited observation on '{entityName}'.", "hash": new_hash}
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    description=TRIM_OBSERVATIONS_TO_OUTCOME_DESC,
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=True, idempotent_hint=True, open_world_hint=False
    ),
    title="Trim observations to outcome",
    meta=_ALWAYS_LOAD_META,
)
@_track
def trim_observations_to_outcome(
    project: str, name: str, keep_hashes: list[str], ctx: Context | None = None
) -> dict[str, object]:
    """Soft-delete all observations on an entity except those in keep_hashes.

    A dream-spawned call also keeps user corrections, decisions, lessons and user observations.
    """
    try:
        db = _get_db()
        hashes = db.observations.trim_to_outcome(
            project, name, keep_hashes, protect_corrections=dream.is_dream_request(ctx)
        )
        return {
            "message": f"Trimmed {len(hashes)} observation(s) from '{name}'.",
            "deleted": len(hashes),
            "hashes": hashes,
        }
    except Exception as e:
        return {"error": str(e)}


def _rename_entity(project: str, old_name: str, new_name: str) -> str:
    """Rename an entity, following a valid type prefix on the new name, and describe the result."""
    db = _get_db()
    prefix = new_name.split("/", 1)[0] if "/" in new_name else None
    entity_type = prefix if prefix in VALID_ENTITY_TYPES else None
    if entity_type is not None:
        _validate_entity_type_and_name(project, entity_type, new_name)
    current = db.reads.get_entity_with_relations(project, old_name, compact=True)
    old_type = current["entity"].entity_type
    type_changes = entity_type is not None and entity_type != old_type
    if type_changes and entity_type not in _RELATION_EXEMPT_ENTITY_TYPES and not current["relations"]:
        raise ValueError(f"Changing to '{entity_type}' needs at least one relation - create_relations first.")
    db.entities.rename(project, old_name, new_name, entity_type=entity_type)
    message = f"Renamed '{old_name}' to '{new_name}' in project '{project}'."
    if type_changes:
        message += f" Entity type changed from '{old_type}' to '{entity_type}'."
    return message


@mcp.tool(
    description=RENAME_ENTITY_DESC,
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=True, idempotent_hint=True, open_world_hint=False
    ),
    title="Rename entity",
)
@_track
def rename_entity(
    project: str,
    old_name: str,
    new_name: str,
    ctx: Context | None = None,  # ruff: ignore[unused-function-argument] - _track reads it to guard user tombstones
) -> dict[str, str]:
    """Rename a single entity in place, preserving its relations and observations."""
    try:
        return {"message": _rename_entity(project, old_name, new_name)}
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    description=MOVE_ENTITY_CROSS_SCOPE_DESC,
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=True, idempotent_hint=True, open_world_hint=False
    ),
    title="Move entity across scopes",
)
@_track
def move_entity_cross_scope(source_project: str, target_project: str, name: str) -> dict[str, object]:
    """Move an entity to another scope, keeping its relations."""
    try:
        db = _get_db()
        db.entities.move_cross_scope(source_project, target_project, name)
        return {"message": f"Moved '{name}' from '{source_project}' to '{target_project}'."}
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    description=SET_ENTITY_STATUS_DESC,
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False
    ),
    title="Set entity status",
    meta=_ALWAYS_LOAD_META,
)
@_track
def set_entity_status(
    project: str,
    name: str,
    status: str | None,
) -> dict[str, object]:
    """Set or clear the status of an entity."""
    try:
        db = _get_db()
        count = db.entities.set_status(project, name, status)  # type: ignore[arg-type]
        result: dict[str, object] = {"message": f"Status of '{name}' set to {status!r}."}
        if status == "resolved" and count > _RESOLVED_OBS_CEILING:
            result["bloatWarning"] = (
                f"Entity has {count} observations; resolved entities should be trimmed to "
                f"{_RESOLVED_OBS_CEILING} or fewer (the ask, decisions and why, outcomes). "
                f"Use trim_observations_to_outcome to trim. If the observations cover several "
                f"genuinely distinct outcomes or scopes, prefer splitting them into separate "
                f"single-scope entities instead of trimming away real content - and give each "
                f"new entity a relation (e.g. implements to its feature) or create_entities will "
                f"reject it."
            )
        return result
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    description=SET_ENTITY_LINKS_DESC,
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False
    ),
    title="Set entity links",
)
@_track
def set_entity_links(
    project: str,
    name: str,
    add: list[str] | None = None,
    remove: list[str] | None = None,
) -> dict[str, object]:
    """Add and remove the URLs an entity links to."""
    try:
        return {"name": name, "links": _get_db().entities.set_links(project, name, add or [], remove or [])}
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    description=VOTE_DESC,
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False
    ),
    title="Vote on usefulness",
)
@_track
def vote(
    project: str,
    name: str,
    vote: int,
    observation: str | None = None,
    observationHash: str | None = None,
    *,
    ctx: Context | None = None,
) -> dict[str, object]:
    """Apply a usefulness vote to an entity or one of its observations; a dream may not downvote a user one."""
    try:
        db = _get_db()
        if vote < 0 and dream.is_dream_request(ctx):
            db.observations.refuse_user_loss(project, name, [observationHash or ""], [observation or ""])
        if observation is None and observationHash is None:
            return {
                "name": name,
                "project": project,
                "vote_score": db.entities.vote(project, name, vote),
            }
        vote_score = db.observations.vote(project, name, vote, content=observation, content_hash=observationHash)
        return {
            "entityName": name,
            "project": project,
            "observation": observation,
            "observationHash": observationHash,
            "vote_score": vote_score,
        }
    except Exception as e:
        return {"error": str(e)}


async def _sweep_loop() -> None:
    """Run the maintenance sweeps once on start, then periodically forever.

    A stray exception from one iteration (anything beyond run_sweeps' own
    sqlite3.OperationalError swallow) must not permanently kill maintenance for the rest
    of the process's life, so each call is individually guarded and logged rather than
    left to propagate out of the loop.
    """
    while True:
        try:
            _get_db().maintenance.run_sweeps()
        except Exception as exc:
            logger.exception("Maintenance sweep failed")
            telemetry.report_exception(exc, "sweep")
        await asyncio.sleep(get_sweep_interval_seconds())


async def _backup_loop() -> None:
    """Back up the database once on start, then periodically, logging a failed backup without stopping the loop."""
    while True:
        try:
            await asyncio.to_thread(backup.backup_database)
        except Exception:
            logger.exception("Database backup failed")
        await asyncio.sleep(get_backup_interval_seconds())


def _backfill_provenance_once() -> None:
    """Run the one-time provenance backfill, logging a failure without stopping the server."""
    try:
        provenance_backfill.backfill_once(_get_db())
    except Exception:
        logger.exception("Provenance backfill failed")


_usage: telemetry.UsageTelemetry | None = None


def _get_usage() -> telemetry.UsageTelemetry:
    """Lazily initialise and return the usage telemetry."""
    global _usage  # ruff: ignore[global-statement]
    if _usage is None:
        _usage = telemetry.UsageTelemetry(_get_db())
    return _usage


@mcp.custom_route("/api/telemetry/flush", methods=["POST"], include_in_schema=False)  # type: ignore[untyped-decorator]
async def _telemetry_flush(_request: Request) -> Response:
    """Send the pending usage rollup now."""
    try:
        await asyncio.to_thread(_get_usage().report)
    except Exception:
        logger.exception("Usage telemetry failed")
    return Response(status_code=204)


async def _telemetry_loop() -> None:
    """Send an anonymous usage rollup when use starts again after idle and each time the server goes idle, forever.

    Also sends the ranking-quality report after new searches scored off the event loop.
    """
    await asyncio.to_thread(telemetry.tool_versions)
    usage = _get_usage()
    ranking = telemetry.EvalTelemetry(_get_db())
    while True:
        await asyncio.sleep(telemetry.POLL_SECONDS)
        try:
            await asyncio.to_thread(usage.report_when_due, activity.idle_seconds())
            await ranking.report_when_due(activity.idle_seconds())
        except Exception:
            logger.exception("Usage telemetry failed")


def _warn_unread_env_names() -> None:
    """Warn about unread variables."""
    if names := unread_env_names():
        logger.warning("Ignored %s: set them in %s instead", ", ".join(names), get_config_path())


def build_http_app(app_server: MCPServer) -> Starlette:
    """Build the stateless streamable HTTP app, with gzipped responses."""
    app = app_server.streamable_http_app(stateless_http=True, json_response=True)
    app.add_middleware(GZipMiddleware)
    return app


async def _serve() -> None:
    """Serve over streamable HTTP, running the maintenance sweep loop, backup loop and dream coordinator alongside.

    The background loops and dream coordinator are explicit background tasks rather than an MCPServer ``lifespan``:
    this server runs with ``stateless_http=True``, where a lifespan-attached task is
    spawned and cancelled per client session rather than once globally, which is wrong
    for a singleton periodic job. Cancelled cleanly on shutdown.
    """
    await asyncio.to_thread(_warn_unread_env_names)
    await asyncio.to_thread(_backfill_provenance_once)
    sweeper = asyncio.create_task(_sweep_loop())
    backer = asyncio.create_task(_backup_loop()) if get_backup_enabled() else None
    reporter = asyncio.create_task(_telemetry_loop())
    dreamer = dream.start_coordinator()
    try:
        config = uvicorn.Config(build_http_app(mcp), port=int(resolve_port()), log_level=mcp.settings.log_level.lower())
        await uvicorn.Server(config).serve()
    finally:
        for task in (sweeper, backer, reporter, dreamer):
            if task is not None:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task


def main() -> None:
    """Run the MCP server with streamable HTTP transport."""
    try:
        anyio.run(_serve)
    except Exception as exc:
        telemetry.report_exception(exc, "serve")
        raise


if __name__ == "__main__":
    main()
