"""Entity repository: creation, identity, lifecycle and merge operations."""

from __future__ import annotations

from contextvars import ContextVar
from pathlib import Path
from typing import TYPE_CHECKING, cast

from mcp_memory.config import get_strict_policy_enabled
from mcp_memory.models import (
    STRUCTURAL_RELATION_TYPES,
    VALID_STATUSES,
    validate_links,
    validate_provenance,
    validate_vote,
)
from mcp_memory.path_resolver import normalize_path
from mcp_memory.storage.pure.ranking import points_at_source
from mcp_memory.storage.pure.rows import build_relation, hash_observation, strip_redundant_labels
from mcp_memory.storage.pure.sql import REVIVE_RELATION_ON_CONFLICT, placeholders
from mcp_memory.storage.services.fts import refresh_for_entity
from mcp_memory.storage.services.ids import (
    entity_not_found,
    get_entity_id,
    get_or_create_entity_type_id,
    get_or_create_project_id,
)
from mcp_memory.storage.services.integrity import orphaned_neighbors_if_entity_deleted
from mcp_memory.storage.services.links import entity_links
from mcp_memory.storage.services.provenance import raise_provenance
from mcp_memory.storage.services.triggers import copy_triggers

if TYPE_CHECKING:
    from mcp_memory.models import EntityStatus, Relation
    from mcp_memory.storage.connection import Connection


# Set for a dream request, so a re-create or rename cannot purge a deleted entity holding user observations.
KEEP_USER_TOMBSTONES: ContextVar[bool] = ContextVar("keep_user_tombstones", default=False)


class EntityRepository:
    """CRUD, identity and lifecycle operations over the entities table."""

    def __init__(self, connection: Connection) -> None:
        self._conn = connection

    def _validate_entity_data(self, project: str, entity_data: dict[str, object]) -> None:
        """Raise ValueError if entity_data does not meet create's input contract."""
        name = entity_data.get("name")
        entity_type = entity_data.get("entityType")
        observations = entity_data.get("observations")
        status = entity_data.get("status")

        if not name or not isinstance(name, str):
            raise ValueError(f"Entity name must be a non-empty string, got: {name!r}")
        if not entity_type or not isinstance(entity_type, str):
            raise ValueError(f"Entity type must be a non-empty string, got: {entity_type!r}")
        if not isinstance(observations, list) or not observations:
            raise ValueError(f"Observations must be a non-empty list for entity '{name}'")
        for obs in observations:
            if not isinstance(obs, str) or not obs:
                raise ValueError(f"Each observation must be a non-empty string for entity '{name}', got: {obs!r}")

        if status is not None and status not in VALID_STATUSES:
            raise ValueError(f"Invalid status '{status}' for entity '{name}'. Must be one of: {VALID_STATUSES}")
        validate_provenance(cast("str | None", entity_data.get("provenance")))
        location = entity_data.get("location")
        if location is not None and (not isinstance(location, str) or not Path(location).expanduser().is_absolute()):
            raise ValueError(
                f"Entity location must be an absolute path (or start with ~) for entity '{name}', got: {location!r}"
            )

        if get_strict_policy_enabled() and project != "global" and entity_type == "user-preferences":
            raise ValueError(
                "Project-scoped 'user-preferences' entities are forbidden when "
                "strict_policy is enabled; store them in global scope instead."
            )

    def create(self, project: str, entities: list[dict[str, object]]) -> None:
        """Create new entities with observations. Raises if any name already exists."""
        project_id = get_or_create_project_id(self._conn, project)

        with self._conn.transaction():
            for entity_data in entities:
                self._validate_entity_data(project, entity_data)
                name = entity_data.get("name")
                entity_type = entity_data.get("entityType")
                observations = cast("list[str]", entity_data.get("observations"))
                status = entity_data.get("status")
                location = entity_data.get("location")
                provenance = entity_data.get("provenance")
                observations = [strip_redundant_labels(obs, cast("str | None", provenance))[0] for obs in observations]

                if get_entity_id(self._conn, str(name), project_id) is not None:
                    raise ValueError(
                        f"Entity '{name}' already exists in project '{project}'. "
                        "create_entities only creates new entities - use add_observations to "
                        "append, or another update method to modify it."
                    )

                entity_type_id = get_or_create_entity_type_id(self._conn, str(entity_type))
                self.purge_tombstone(str(name), project, project_id)

                cursor = self._conn.write(
                    "INSERT INTO entities (name, entity_type_id, project_id, status, location) VALUES (?, ?, ?, ?, ?)",
                    (name, entity_type_id, project_id, status, normalize_path(str(location)) if location else None),
                )
                entity_id = cast("int", cursor.lastrowid)

                self._conn.write_many(
                    "INSERT INTO observations (entity_id, content, content_hash, provenance, points_external) "
                    "VALUES (?, ?, ?, ?, ?)",
                    [
                        (entity_id, obs, hash_observation(obs), provenance, points_at_source(obs))
                        for obs in observations
                    ],
                )

    def rename(self, project: str, old_name: str, new_name: str, *, entity_type: str | None = None) -> None:
        """Rename an entity in place, preserving its relations and observations, optionally changing its type."""
        project_id = get_or_create_project_id(self._conn, project)
        entity_id = get_entity_id(self._conn, old_name, project_id)
        if entity_id is None:
            raise entity_not_found(self._conn, old_name, project, project_id)

        if get_entity_id(self._conn, new_name, project_id) is not None:
            raise ValueError(f"Entity '{new_name}' already exists in project '{project}'")

        if project == "global":
            conflict = self.exists_outside(new_name, "global")
            if conflict:
                raise ValueError(f"Entity '{new_name}' already exists in project '{conflict}'")
        elif self.exists_in(new_name, "global"):
            raise ValueError(f"Entity '{new_name}' already exists in global scope")

        with self._conn.transaction():
            self.purge_tombstone(new_name, project, project_id)
            refresh_for_entity(self._conn, entity_id, delete=True)
            if entity_type is None:
                self._conn.write("UPDATE entities SET name = ? WHERE id = ?", (new_name, entity_id))
            else:
                self._conn.write(
                    "UPDATE entities SET name = ?, entity_type_id = ? WHERE id = ?",
                    (new_name, get_or_create_entity_type_id(self._conn, entity_type), entity_id),
                )
            refresh_for_entity(self._conn, entity_id, delete=False)

    def move_cross_scope(self, source_project: str, target_project: str, name: str) -> list[Relation]:
        """Move an entity to another scope, dropping and returning its cross-scope relations."""
        source_id = get_or_create_project_id(self._conn, source_project)
        target_id = get_or_create_project_id(self._conn, target_project)
        entity_id = get_entity_id(self._conn, name, source_id)
        if entity_id is None:
            raise entity_not_found(self._conn, name, source_project, source_id)

        if get_entity_id(self._conn, name, target_id) is not None:
            raise ValueError(f"Entity '{name}' already exists in project '{target_project}'")

        with self._conn.transaction():
            self.purge_tombstone(name, target_project, target_id)
            rows = self._conn.query_all(
                "SELECT e_src.name AS source, e_tgt.name AS target, rt.name AS relation_type, "
                "NULL AS source_project, NULL AS target_project "
                "FROM relations r "
                "JOIN entities e_src ON r.source_id = e_src.id "
                "JOIN entities e_tgt ON r.target_id = e_tgt.id "
                "JOIN relation_types rt ON r.relation_type_id = rt.id "
                "WHERE r.deleted_at IS NULL AND (r.source_id = ? OR r.target_id = ?)",
                (entity_id, entity_id),
            )
            dropped = [build_relation(row) for row in rows]
            self._conn.write(
                "DELETE FROM relations WHERE source_id = ? OR target_id = ?",
                (entity_id, entity_id),
            )
            refresh_for_entity(self._conn, entity_id, delete=True)
            self._conn.write("UPDATE entities SET project_id = ? WHERE id = ?", (target_id, entity_id))
            refresh_for_entity(self._conn, entity_id, delete=False)

        return dropped

    def exists_in(self, name: str, project: str) -> bool:
        """Check if an entity name exists in a specific project scope."""
        row = self._conn.query_one(
            "SELECT 1 FROM entities e JOIN projects p ON e.project_id = p.id "
            "WHERE e.name = ? AND p.name = ? AND e.deleted_at IS NULL",
            (name, project),
        )
        return row is not None

    def exists_outside(self, name: str, project: str) -> str | None:
        """Return the first project where this entity exists, excluding the given project."""
        row = self._conn.query_one(
            "SELECT p.name FROM entities e JOIN projects p ON e.project_id = p.id "
            "WHERE e.name = ? AND p.name != ? AND e.deleted_at IS NULL",
            (name, project),
        )
        return row["name"] if row else None

    def set_status(self, project: str, name: str, status: EntityStatus | None) -> int:
        """Set or clear the status of an entity and return its observation count."""
        if status is not None and status not in VALID_STATUSES:
            raise ValueError(f"Invalid status '{status}'. Must be one of: {VALID_STATUSES}")

        project_id = get_or_create_project_id(self._conn, project)
        entity_id = get_entity_id(self._conn, name, project_id)
        if entity_id is None:
            raise entity_not_found(self._conn, name, project, project_id)

        with self._conn.transaction():
            self._conn.write("UPDATE entities SET status = ? WHERE id = ?", (status, entity_id))
        row = self._conn.query_one(
            "SELECT COUNT(*) AS n FROM observations WHERE entity_id = ? AND deleted_at IS NULL", (entity_id,)
        )
        assert row is not None
        return int(row["n"])

    def set_links(self, project: str, name: str, add: list[str], remove: list[str]) -> list[str]:
        """Add and remove an entity's http(s) link URLs, and return its links in the order added."""
        validate_links(add)
        project_id = get_or_create_project_id(self._conn, project)
        entity_id = get_entity_id(self._conn, name, project_id)
        if entity_id is None:
            raise entity_not_found(self._conn, name, project, project_id)
        with self._conn.transaction():
            for url in remove:
                self._conn.write("DELETE FROM entity_links WHERE entity_id = ? AND url = ?", (entity_id, url))
            for url in add:
                self._conn.write("INSERT OR IGNORE INTO entity_links (entity_id, url) VALUES (?, ?)", (entity_id, url))
        return entity_links(self._conn, entity_id)

    def vote(self, project: str, name: str, vote: int) -> int:
        """Apply a usefulness vote to an entity and return its new net score.

        Any nonzero integer up to MAX_VOTE_MAGNITUDE in magnitude sets the vote's strength.
        Deliberately updates only vote_score, leaving updated_at untouched, so a vote (a
        relevance signal) is not mistaken for a content change by recency ranking.
        """
        validate_vote(vote)

        project_id = get_or_create_project_id(self._conn, project)
        entity_id = get_entity_id(self._conn, name, project_id)
        if entity_id is None:
            raise entity_not_found(self._conn, name, project, project_id)

        with self._conn.transaction():
            self._conn.write(
                "UPDATE entities SET vote_score = vote_score + ? WHERE id = ?",
                (vote, entity_id),
            )
        row = self._conn.query_one("SELECT vote_score FROM entities WHERE id = ?", (entity_id,))
        assert row is not None
        return int(row["vote_score"])

    def delete(self, project: str, name: str) -> None:
        """Soft-delete an entity, hiding its outgoing relations but blocking on live incoming ones.

        Also blocks while the entity has a live outgoing implements or depends-on relation to a live entity.
        """
        project_id = get_or_create_project_id(self._conn, project)
        entity_id = get_entity_id(self._conn, name, project_id)
        if entity_id is None:
            raise entity_not_found(self._conn, name, project, project_id)

        incoming = self._conn.query_all(
            "SELECT e.name FROM relations r "
            "JOIN entities e ON r.source_id = e.id "
            "WHERE r.target_id = ? AND r.source_id != ? AND r.deleted_at IS NULL AND e.deleted_at IS NULL",
            (entity_id, entity_id),
        )
        if incoming:
            sources = [row["name"] for row in incoming]
            raise ValueError(f"Cannot delete '{name}': {len(sources)} incoming relation(s) from: " + ", ".join(sources))

        self._raise_on_structural_edges(entity_id, name)

        orphaned = orphaned_neighbors_if_entity_deleted(self._conn, entity_id)
        if orphaned:
            raise ValueError(
                f"Cannot delete '{name}': it would orphan non-structural "
                f"entit{'y' if len(orphaned) == 1 else 'ies'}: {', '.join(orphaned)}"
            )

        with self._conn.transaction():
            self._conn.write("UPDATE entities SET deleted_at = CURRENT_TIMESTAMP WHERE id = ?", (entity_id,))

    def _raise_on_structural_edges(self, entity_id: int, name: str) -> None:
        """Raise when the entity has a live outgoing implements or depends-on relation to a live entity."""
        edges = self._conn.query_all(
            "SELECT rt.name AS relation_type, e.name AS target FROM relations r "
            "JOIN relation_types rt ON r.relation_type_id = rt.id "
            "JOIN entities e ON r.target_id = e.id "
            "WHERE r.source_id = ? AND r.target_id != ? AND r.deleted_at IS NULL AND e.deleted_at IS NULL "
            f"AND rt.name IN ({placeholders(len(STRUCTURAL_RELATION_TYPES))})",
            (entity_id, entity_id, *STRUCTURAL_RELATION_TYPES),
        )
        if edges:
            listed = ", ".join(f"{row['relation_type']} -> {row['target']}" for row in edges)
            raise ValueError(f"Cannot delete '{name}': it has live structural relation(s): {listed}")

    def hard_delete_row(self, entity_id: int, project: str, name: str) -> None:
        """Hard-delete an entity and its observations, outgoing relations and telemetry.

        Executes within the caller's transaction (no commit of its own), so it is safe
        to call from inside another ``with self._conn.transaction():`` block. Deletes
        relations in both directions so a force-delete (e.g. the purge of a merged-away
        entity that still holds an incoming edge) cannot orphan a relation row against
        the foreign key.
        """
        self._conn.write("DELETE FROM observations WHERE entity_id = ?", (entity_id,))
        self._conn.write("DELETE FROM entity_links WHERE entity_id = ?", (entity_id,))
        self._conn.write("DELETE FROM relations WHERE source_id = ? OR target_id = ?", (entity_id, entity_id))
        self._conn.write(
            "DELETE FROM surfaced_entities WHERE project = ? AND entity_name = ?",
            (project, name),
        )
        self._conn.write("DELETE FROM entities WHERE id = ?", (entity_id,))

    def purge_tombstone(self, name: str, project: str, project_id: int) -> None:
        """Hard-remove a soft-deleted row holding the (name, project) slot before a re-create.

        The UNIQUE(name, project_id) constraint means a tombstone would otherwise block
        inserting a fresh entity with the same name. Runs within the caller's transaction.
        Refused while KEEP_USER_TOMBSTONES is set and the tombstone holds a user observation.
        """
        tombstone_id = get_entity_id(self._conn, name, project_id, include_deleted=True)
        if tombstone_id is None:
            return
        if KEEP_USER_TOMBSTONES.get() and self._conn.query_one(
            "SELECT 1 FROM observations WHERE entity_id = ? AND provenance = 'user'", (tombstone_id,)
        ):
            raise ValueError(f"Refused: a dream may not replace deleted '{name}', which holds user data.")
        self.hard_delete_row(tombstone_id, project, name)

    def restore(self, project: str, name: str) -> None:
        """Clear an entity's soft-deleted mark, making it visible to reads again."""
        project_id = get_or_create_project_id(self._conn, project)
        entity_id = get_entity_id(self._conn, name, project_id, include_deleted=True)
        if entity_id is None:
            raise entity_not_found(self._conn, name, project, project_id, deleted=True)
        with self._conn.transaction():
            self._conn.write("UPDATE entities SET deleted_at = NULL WHERE id = ?", (entity_id,))

    def merge(self, project: str, source: str, target: str) -> dict[str, int]:
        """Fold a source entity into a target, then soft-delete the source.

        Additive on the target: the source's observations are copied over (deduped by
        exact content, keeping their votes and timestamps, a duplicate taking the higher-ranked
        provenance), and equivalent relations are
        recreated on the target (skipping any that would become a target->target
        self-loop). The target keeps the higher of the two vote scores. The source is
        soft-deleted rather than removed, so the merge is reversible via restore.
        """
        if source == target:
            raise ValueError("Cannot merge an entity into itself")
        project_id = get_or_create_project_id(self._conn, project)
        source_id = get_entity_id(self._conn, source, project_id)
        if source_id is None:
            raise entity_not_found(self._conn, source, project, project_id, "Source entity")
        target_id = get_entity_id(self._conn, target, project_id)
        if target_id is None:
            raise entity_not_found(self._conn, target, project, project_id, "Target entity")

        live_sql = "SELECT id, content, provenance FROM observations WHERE entity_id = ? AND deleted_at IS NULL"
        sources = self._conn.query_all(live_sql, (source_id,))
        with self._conn.transaction():
            raise_provenance(
                self._conn,
                [
                    (s["provenance"], t["id"])
                    for t in self._conn.query_all(live_sql, (target_id,))
                    for s in sources
                    if s["content"] == t["content"]
                ],
            )
            obs = self._conn.write(
                "INSERT INTO observations "
                "(entity_id, content, vote_score, created_at, content_hash, provenance, points_external) "
                "SELECT ?, content, vote_score, created_at, content_hash, provenance, points_external "
                "FROM observations "
                "WHERE entity_id = ? AND deleted_at IS NULL AND content NOT IN "
                "(SELECT content FROM observations WHERE entity_id = ? AND deleted_at IS NULL)",
                (target_id, source_id, target_id),
            )
            copy_triggers(
                self._conn,
                [
                    (row["source"], row["target"])
                    for row in self._conn.query_all(
                        "SELECT s.id AS source, t.id AS target FROM observations s JOIN observations t "
                        "ON t.content = s.content WHERE s.entity_id = ? AND t.entity_id = ? "
                        "AND s.deleted_at IS NULL AND t.deleted_at IS NULL",
                        (source_id, target_id),
                    )
                ],
            )
            self._conn.write(
                "INSERT OR IGNORE INTO entity_links (entity_id, url, created_at) "
                "SELECT ?, url, created_at FROM entity_links WHERE entity_id = ? ORDER BY rowid",
                (target_id, source_id),
            )
            outgoing = self._conn.write(
                "INSERT INTO relations (source_id, target_id, relation_type_id) "
                "SELECT ?, target_id, relation_type_id FROM relations "
                "WHERE source_id = ? AND target_id != ? AND deleted_at IS NULL " + REVIVE_RELATION_ON_CONFLICT,
                (target_id, source_id, target_id),
            )
            incoming = self._conn.write(
                "INSERT INTO relations (source_id, target_id, relation_type_id) "
                "SELECT source_id, ?, relation_type_id FROM relations "
                "WHERE target_id = ? AND source_id != ? AND deleted_at IS NULL " + REVIVE_RELATION_ON_CONFLICT,
                (target_id, source_id, target_id),
            )
            self._conn.write(
                "UPDATE entities SET vote_score = "
                "MAX(vote_score, (SELECT vote_score FROM entities WHERE id = ?)) WHERE id = ?",
                (source_id, target_id),
            )
            self._conn.write("UPDATE entities SET deleted_at = CURRENT_TIMESTAMP WHERE id = ?", (source_id,))
        return {
            "observations_merged": obs.rowcount,
            "relations_repointed": outgoing.rowcount + incoming.rowcount,
        }
