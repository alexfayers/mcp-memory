"""Relation-graph repository: create, delete and query relations between entities."""

from __future__ import annotations

from typing import TYPE_CHECKING

from mcp_memory.config import get_strict_policy_enabled
from mcp_memory.models import VALID_RELATION_TYPES, Relation, normalize_relation_type
from mcp_memory.storage.pure.rows import build_relation
from mcp_memory.storage.pure.sql import REVIVE_RELATION_ON_CONFLICT, placeholders
from mcp_memory.storage.services.ids import (
    entity_not_found,
    get_entity_id,
    get_entity_type_name,
    get_or_create_project_id,
    get_or_create_relation_type_id,
    get_project_id,
)
from mcp_memory.storage.services.integrity import would_be_orphaned_by_relation_delete

if TYPE_CHECKING:
    from mcp_memory.storage.connection import Connection


def _relation_select(placeholders_sql: str) -> str:
    """Build the relation-lookup SELECT shared by the project-scoped and cross-project reads.

    Both select each endpoint's project name. The entity ids already bound the scope, so a
    relation whose other endpoint is in another project is returned too.
    """
    return (
        f"SELECT e_src.name AS source, e_tgt.name AS target, rt.name AS relation_type, "
        f"p_src.name AS source_project, p_tgt.name AS target_project "
        f"FROM relations r "
        f"JOIN entities e_src ON r.source_id = e_src.id "
        f"JOIN entities e_tgt ON r.target_id = e_tgt.id "
        f"JOIN relation_types rt ON r.relation_type_id = rt.id "
        f"JOIN projects p_src ON e_src.project_id = p_src.id "
        f"JOIN projects p_tgt ON e_tgt.project_id = p_tgt.id "
        f"WHERE "
        f"r.deleted_at IS NULL AND e_src.deleted_at IS NULL AND e_tgt.deleted_at IS NULL "
        f"AND (r.source_id IN ({placeholders_sql}) "
        f"OR r.target_id IN ({placeholders_sql}))"
    )


def _target_scope(connection: Connection, project: str, project_id: int, target_project: str | None) -> tuple[str, int]:
    """Return the name and id of the project holding a relation's target, defaulting to the source's."""
    if target_project is None or target_project == project:
        return project, project_id
    target_project_id = get_project_id(connection, target_project)
    if target_project_id is None:
        raise ValueError(f"Target project '{target_project}' not found")
    return target_project, target_project_id


class RelationRepository:
    """Repository for creating, deleting and querying relations between entities."""

    def __init__(self, connection: Connection) -> None:
        self._conn = connection

    def create(self, project: str, relations: list[Relation]) -> None:
        """Create relations between entities, ignoring duplicates and reviving soft-deleted ones."""
        project_id = get_or_create_project_id(self._conn, project)

        with self._conn.transaction():
            for relation in relations:
                if relation.source == relation.target:
                    raise ValueError(f"Self-referential relation not allowed: '{relation.source}'")
                source_id = get_entity_id(self._conn, relation.source, project_id)
                if source_id is None:
                    raise entity_not_found(self._conn, relation.source, project, project_id, "Source entity")
                target_project, target_project_id = _target_scope(
                    self._conn, project, project_id, relation.target_project
                )
                target_id = get_entity_id(self._conn, relation.target, target_project_id)
                if target_id is None:
                    raise entity_not_found(
                        self._conn, relation.target, target_project, target_project_id, "Target entity"
                    )
                source_type = get_entity_type_name(self._conn, source_id)
                target_type = get_entity_type_name(self._conn, target_id)
                if source_type == "task" and target_type == "project" and relation.relation_type == "belongs-to":
                    raise ValueError(
                        "task -> project 'belongs-to' relations are not allowed; link the task "
                        "to the feature it implements with 'implements'. If no feature fits, "
                        "create one named for the capability (feature/<project>/<capability>) in the same "
                        "create_entities call when the task is new."
                    )
                if get_strict_policy_enabled() and source_type == "task" and target_type == "project":
                    raise ValueError(
                        "Direct task -> project relations are forbidden when strict_policy "
                        "is enabled; link the task to its feature with 'implements' instead."
                    )
                relation_type = normalize_relation_type(relation.relation_type)
                if relation_type not in VALID_RELATION_TYPES:
                    raise ValueError(
                        f"Invalid relation type '{relation.relation_type}' "
                        f"(normalized to '{relation_type}'). "
                        f"Valid types: {sorted(VALID_RELATION_TYPES)}"
                    )
                relation_type_id = get_or_create_relation_type_id(self._conn, relation_type)
                self._conn.write(
                    "INSERT INTO relations (source_id, target_id, relation_type_id) VALUES (?, ?, ?) "
                    + REVIVE_RELATION_ON_CONFLICT,
                    (source_id, target_id, relation_type_id),
                )

    def delete(
        self, project: str, source: str, target: str, relation_type: str, target_project: str | None = None
    ) -> None:
        """Soft-delete a specific relation between two entities."""
        project_id = get_or_create_project_id(self._conn, project)
        source_id = get_entity_id(self._conn, source, project_id)
        if source_id is None:
            raise entity_not_found(self._conn, source, project, project_id, "Source entity")
        target_project, target_project_id = _target_scope(self._conn, project, project_id, target_project)
        target_id = get_entity_id(self._conn, target, target_project_id)
        if target_id is None:
            raise entity_not_found(self._conn, target, target_project, target_project_id, "Target entity")

        row = self._conn.query_one(
            "SELECT id FROM relation_types WHERE name = ?", (normalize_relation_type(relation_type),)
        )
        if row is None:
            raise ValueError(f"Relation type '{relation_type}' not found")

        orphaned: list[str] = []
        if would_be_orphaned_by_relation_delete(self._conn, source_id, source_id, target_id, row["id"]):
            orphaned.append(source)
        if would_be_orphaned_by_relation_delete(self._conn, target_id, source_id, target_id, row["id"]):
            orphaned.append(target)
        if orphaned:
            raise ValueError(
                "Cannot delete relation: it would orphan non-structural "
                f"entit{'y' if len(orphaned) == 1 else 'ies'}: {', '.join(orphaned)}"
            )

        with self._conn.transaction():
            cursor = self._conn.write(
                "UPDATE relations SET deleted_at = CURRENT_TIMESTAMP "
                "WHERE source_id = ? AND target_id = ? AND relation_type_id = ? AND deleted_at IS NULL",
                (source_id, target_id, row["id"]),
            )
            if cursor.rowcount == 0:
                raise ValueError(
                    f"Relation '{source}' -> '{target}' ({relation_type}) not found in project '{project}'"
                )

    def restore(
        self, project: str, source: str, target: str, relation_type: str, target_project: str | None = None
    ) -> None:
        """Clear a relation's soft-deleted mark, making it visible again. Restoring a live relation is a no-op."""
        project_id = get_or_create_project_id(self._conn, project)
        source_id = get_entity_id(self._conn, source, project_id)
        if source_id is None:
            raise entity_not_found(self._conn, source, project, project_id, "Source entity")
        target_project, target_project_id = _target_scope(self._conn, project, project_id, target_project)
        target_id = get_entity_id(self._conn, target, target_project_id)
        if target_id is None:
            raise entity_not_found(self._conn, target, target_project, target_project_id, "Target entity")

        with self._conn.transaction():
            cursor = self._conn.write(
                "UPDATE relations SET deleted_at = NULL WHERE source_id = ? AND target_id = ? "
                "AND relation_type_id = (SELECT id FROM relation_types WHERE name = ?)",
                (source_id, target_id, normalize_relation_type(relation_type)),
            )
            if cursor.rowcount == 0:
                raise ValueError(
                    f"Relation '{source}' -> '{target}' ({relation_type}) not found in project '{project}'"
                )

    def for_entities(self, project_id: int, entity_ids: list[int]) -> list[Relation]:
        """Return relations touching any of the given entities, scoped to one project."""
        if not entity_ids:
            return []
        ph = placeholders(len(entity_ids))
        rows = self._conn.query_all(
            _relation_select(ph),
            [*entity_ids, *entity_ids],
        )
        scope = self._conn.query_all("SELECT name FROM projects WHERE id = ?", (project_id,))[0]["name"]
        return [build_relation(row, scope) for row in rows]

    def for_entity_ids(self, entity_ids: list[int]) -> dict[str, list[Relation]]:
        """Return relations touching any of the given entities across all projects, keyed by
        owning project name.

        The source entity's project owns the relation. A target in another project is named
        by ``target_project``.
        """
        if not entity_ids:
            return {}
        ph = placeholders(len(entity_ids))
        rows = self._conn.query_all(
            _relation_select(ph),
            [*entity_ids, *entity_ids],
        )
        by_project: dict[str, list[Relation]] = {}
        for row in rows:
            by_project.setdefault(row["source_project"], []).append(build_relation(row))
        return by_project
