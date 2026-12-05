"""Best-effort maintenance sweeps: telemetry pruning, orphan GC, purge and archival."""

from __future__ import annotations

import sqlite3
from typing import TYPE_CHECKING

from mcp_memory.config import (
    get_archive_enabled,
    get_call_metrics_retention_days,
    get_gc_enabled,
    get_purge_enabled,
    get_purge_grace_days,
    get_surfaced_retention_days,
)
from mcp_memory.models import STRUCTURAL_ENTITY_TYPES, STRUCTURAL_RELATION_TYPES
from mcp_memory.storage.pure.ranking import ARCHIVE_STALE_DAYS, PLANNED_REVIEW_DAYS, points_at_source
from mcp_memory.storage.pure.rows import hash_observation
from mcp_memory.storage.pure.sql import days_ago, past_window, placeholders
from mcp_memory.storage.repositories.projects import ORPHAN_GC, PURGE_GRACE

if TYPE_CHECKING:
    from mcp_memory.storage.connection import Connection
    from mcp_memory.storage.repositories.entities import EntityRepository
    from mcp_memory.storage.repositories.telemetry import TelemetryRepository

# Vote score at or below which an orphan becomes eligible for autonomous GC. dream.py imports
# this so the dream's saturation-floor prose and the GC reap threshold share one value.
GC_DOWNVOTE_FLOOR = -10

# A live entity untouched past a days_ago bound, outside the never-evict set of entities ever
# acted on after being surfaced (a surfaced_entities row with used_at set).
_STALE_SQL = (
    "entities.deleted_at IS NULL AND entities.updated_at < datetime('now', ?) "
    "AND NOT EXISTS (SELECT 1 FROM surfaced_entities s WHERE s.used_at IS NOT NULL "
    "AND s.project = p.name AND s.entity_name = entities.name)"
)


def _has_open_predecessor(entity: str) -> str:
    """Return a SQL predicate: the entity has a live depends-on edge to a live task/ not resolved or archived."""
    return (
        f"EXISTS (SELECT 1 FROM relations dr JOIN relation_types drt ON dr.relation_type_id = drt.id "
        f"JOIN entities pred ON dr.target_id = pred.id "
        f"WHERE dr.source_id = {entity}.id AND drt.name = 'depends-on' AND dr.deleted_at IS NULL "
        f"AND pred.deleted_at IS NULL AND pred.name LIKE 'task/%' "
        f"AND pred.status IS NOT 'resolved' AND pred.status IS NOT 'archived')"
    )


class Maintenance:
    """Best-effort sweeps: telemetry pruning, orphan GC, tombstone purge, and archival."""

    def __init__(self, connection: Connection, entities: EntityRepository, telemetry: TelemetryRepository) -> None:
        self._conn = connection
        self._entities = entities
        self._telemetry = telemetry

    def backfill_observations(self) -> None:
        """Populate content_hash and points_external for any observation missing them. No-op after the first run."""
        rows = self._conn.query_all(
            "SELECT id, content FROM observations WHERE content_hash IS NULL OR points_external IS NULL"
        )
        if not rows:
            return
        with self._conn.transaction():
            for row in rows:
                self._conn.write(
                    "UPDATE observations SET content_hash = COALESCE(content_hash, ?), points_external = ? "
                    "WHERE id = ?",
                    (hash_observation(row["content"]), points_at_source(row["content"]), row["id"]),
                )

    def _purge_soft_deleted(self, grace_days: int) -> int:
        """Hard-delete entities, observations and relations soft-deleted longer than the grace window.

        A scope's own purge_grace window overrides grace_days. A negative window keeps the rows.

        Returns the total number of rows removed.
        """
        rows = self._conn.query_all(
            "SELECT e.id, e.name, p.name AS project FROM entities e "
            "JOIN projects p ON e.project_id = p.id "
            f"WHERE e.deleted_at IS NOT NULL AND {past_window('e.deleted_at', PURGE_GRACE, 'e.project_id')}",
            (grace_days, grace_days),
        )
        with self._conn.transaction():
            for row in rows:
                self._entities.hard_delete_row(row["id"], row["project"], row["name"])
            observations = self._conn.write(
                "DELETE FROM observations WHERE deleted_at IS NOT NULL AND "
                + past_window(
                    "deleted_at", PURGE_GRACE, "(SELECT project_id FROM entities WHERE id = observations.entity_id)"
                ),
                (grace_days, grace_days),
            )
            relations = self._conn.write(
                "DELETE FROM relations WHERE deleted_at IS NOT NULL AND "
                + past_window(
                    "deleted_at", PURGE_GRACE, "(SELECT project_id FROM entities WHERE id = relations.source_id)"
                ),
                (grace_days, grace_days),
            )
        return len(rows) + observations.rowcount + relations.rowcount

    def _gc_downvoted_orphans(self, threshold: int = GC_DOWNVOTE_FLOOR) -> int:
        """Soft-delete downvoted orphan entities, returning the number reaped.

        Reaps an entity that is all of: live, at or below the downvote floor, without a live
        user-provenance observation, not a relation-exempt type, with no live incoming relation
        and no live outgoing structural relation to a live entity, and untouched for longer than its
        scope's orphan_gc window where one is set (a negative window spares it). Removal is a reversible
        soft-delete, so the grace-window purge stays the sole path to permanent removal.
        """
        with self._conn.transaction():
            cursor = self._conn.write(
                f"UPDATE entities SET deleted_at = CURRENT_TIMESTAMP "
                f"WHERE deleted_at IS NULL "
                f"AND vote_score <= ? "
                f"AND NOT EXISTS (SELECT 1 FROM observations o WHERE o.entity_id = entities.id "
                f"AND o.deleted_at IS NULL AND o.provenance = 'user') "
                f"AND entity_type_id NOT IN "
                f"(SELECT id FROM entity_types WHERE name IN "
                f"({placeholders(len(STRUCTURAL_ENTITY_TYPES))})) "
                f"AND NOT EXISTS ("
                f"SELECT 1 FROM relations r "
                f"JOIN entities src ON r.source_id = src.id "
                f"WHERE r.target_id = entities.id AND r.deleted_at IS NULL AND src.deleted_at IS NULL) "
                f"AND NOT EXISTS ("
                f"SELECT 1 FROM relations r "
                f"JOIN relation_types rt ON r.relation_type_id = rt.id "
                f"JOIN entities dst ON r.target_id = dst.id "
                f"WHERE r.source_id = entities.id AND r.target_id != entities.id "
                f"AND r.deleted_at IS NULL AND dst.deleted_at IS NULL "
                f"AND rt.name IN ({placeholders(len(STRUCTURAL_RELATION_TYPES))})) "
                f"AND NOT EXISTS (SELECT 1 FROM project_retention pr "
                f"WHERE pr.project_id = entities.project_id AND pr.setting = ? "
                f"AND NOT {past_window('entities.updated_at', ORPHAN_GC, 'pr.project_id')})",
                (threshold, *STRUCTURAL_ENTITY_TYPES, *STRUCTURAL_RELATION_TYPES, ORPHAN_GC, None, None),
            )
        return cursor.rowcount

    def archive_stale_entities(
        self, threshold_days: int = ARCHIVE_STALE_DAYS, project: str | None = None
    ) -> list[tuple[str, str, str]]:
        """Auto-archive stale resolved entities, returning the archived (project, name, old status) triples.

        Limited to one project when given, otherwise every project. Archives an entity that is
        all of: live, status='resolved', last updated more than threshold_days ago, and outside
        the never-evict set - entities ever acted on after being surfaced (a row in
        surfaced_entities with used_at set). Any write, status change or acted-on retrieval
        bumps updated_at, so renewal is already handled elsewhere.
        """
        with self._conn.transaction():
            rows = self._conn.query_all(
                "SELECT entities.id, p.name AS project, entities.name, entities.status FROM entities "
                "JOIN projects p ON entities.project_id = p.id "
                "WHERE entities.status = 'resolved' AND " + _STALE_SQL + ("" if project is None else " AND p.name = ?"),
                (days_ago(threshold_days), *(() if project is None else (project,))),
            )
            self._conn.write_many(
                "UPDATE entities SET status = 'archived' WHERE id = ?", [(row["id"],) for row in rows]
            )
        return [(row["project"], row["name"], row["status"]) for row in rows]

    def stale_planned_tasks(
        self, threshold_days: int = PLANNED_REVIEW_DAYS, project: str | None = None
    ) -> list[dict[str, object]]:
        """Return each stale planned task/ that no live, unarchived entity relates to, for review.

        Stale and never-evict as in archive_stale_entities. Each row carries project, name,
        vote_score, user_said (any live observation has user provenance) and text (its
        observations joined by newlines). Limited to one project when given.
        """
        rows = self._conn.query_all(
            "SELECT p.name AS project, entities.name, entities.vote_score, "
            "EXISTS (SELECT 1 FROM observations o WHERE o.entity_id = entities.id AND o.deleted_at IS NULL "
            "AND o.provenance = 'user') AS user_said, "
            "(SELECT group_concat(o.content, char(10)) FROM observations o "
            "WHERE o.entity_id = entities.id AND o.deleted_at IS NULL) AS text FROM entities "
            "JOIN projects p ON entities.project_id = p.id "
            "WHERE entities.status = 'planned' AND entities.name LIKE 'task/%' AND NOT EXISTS ("
            "SELECT 1 FROM relations r JOIN entities src ON r.source_id = src.id "
            "WHERE r.target_id = entities.id AND r.deleted_at IS NULL AND src.deleted_at IS NULL "
            "AND src.status IS NOT 'archived') AND NOT "
            + _has_open_predecessor("entities")
            + " AND "
            + _STALE_SQL
            + ("" if project is None else " AND p.name = ?"),
            (days_ago(threshold_days), *(() if project is None else (project,))),
        )
        return [
            {
                "project": row["project"],
                "name": row["name"],
                "vote_score": row["vote_score"],
                "user_said": bool(row["user_said"]),
                "text": row["text"] or "",
            }
            for row in rows
        ]

    def open_tasks(self, project: str | None = None) -> list[tuple[str, str, str | None, str | None, str]]:
        """Return (project, name, location, created_at, observation text) for each live planned or in-progress task/.

        Limited to one project when given, otherwise every project.
        """
        rows = self._conn.query_all(
            "SELECT p.name AS project, e.name, e.location, e.created_at, "
            "group_concat(o.content, char(10)) AS text FROM entities e "
            "JOIN projects p ON e.project_id = p.id "
            "LEFT JOIN observations o ON o.entity_id = e.id AND o.deleted_at IS NULL "
            "WHERE e.deleted_at IS NULL AND e.status IN ('planned', 'in-progress') AND e.name LIKE 'task/%' "
            + ("" if project is None else "AND p.name = ? ")
            + "GROUP BY e.id",
            () if project is None else (project,),
        )
        return [(row["project"], row["name"], row["location"], row["created_at"], row["text"] or "") for row in rows]

    def next_links(self, project: str) -> list[str]:
        """Return the name of each live planned or in-progress task/ in a depends-on chain with no open predecessor."""
        rows = self._conn.query_all(
            "SELECT e.name FROM entities e JOIN projects p ON e.project_id = p.id "
            "WHERE p.name = ? AND e.deleted_at IS NULL AND e.status IN ('planned', 'in-progress') "
            "AND e.name LIKE 'task/%' AND EXISTS (SELECT 1 FROM relations r "
            "JOIN relation_types rt ON r.relation_type_id = rt.id "
            "JOIN entities other ON other.id = CASE WHEN r.source_id = e.id THEN r.target_id ELSE r.source_id END "
            "WHERE e.id IN (r.source_id, r.target_id) AND rt.name = 'depends-on' "
            "AND r.deleted_at IS NULL AND other.deleted_at IS NULL AND other.name LIKE 'task/%') "
            f"AND NOT {_has_open_predecessor('e')} ORDER BY e.created_at",
            (project,),
        )
        return [row["name"] for row in rows]

    def run_sweeps(self) -> None:
        """Run best-effort maintenance in a fixed order, tolerating lock contention.

        Order: prune tool-call telemetry, prune surfaced-entity telemetry, then - each gated
        by its own config flag - orphan GC, soft-delete purge, and stale-entity archival. A
        short-lived process (e.g. the CLI) opening its own connection can race a long-running
        service's write and hit "database is locked" past busy_timeout. None of this is
        required for the caller's own request to succeed, so the whole block is skipped
        silently on contention rather than crashing the command. Does NOT run the
        observation-hash backfill: the composition root calls that separately and
        unprotected, since it is required for correctness rather than best-effort.
        """
        try:
            self._telemetry.prune_tool_calls(get_call_metrics_retention_days())
            self._telemetry.prune_surfaced(get_surfaced_retention_days())
            self._run_gated_sweeps()
        except sqlite3.OperationalError:
            pass

    def _run_gated_sweeps(self) -> None:
        """Run the config-gated sweeps: orphan GC, soft-delete purge, and stale archival."""
        if get_gc_enabled():
            self._gc_downvoted_orphans()
        if get_purge_enabled():
            self._purge_soft_deleted(get_purge_grace_days())
        if get_archive_enabled():
            self.archive_stale_entities()
