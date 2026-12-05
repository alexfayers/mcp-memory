"""Tests for the read-only memory-graph structural audit."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, cast

import pytest

from mcp_memory import api, cli, github_issues, server
from mcp_memory.audit import audit_graph, propose_plan
from mcp_memory.models import Relation
from mcp_memory.storage.pure.rows import hash_observation
from mcp_memory.storage.services.ids import (
    get_entity_id,
    get_or_create_project_id,
    get_or_create_relation_type_id,
)
from tests import soft_delete_store

if TYPE_CHECKING:
    from mcp_memory.storage import Storage
    from tests.conftest import FakeApi


def _names(findings: list[dict[str, object]]) -> set[str]:
    return {f["name"] for f in findings}  # type: ignore[misc]


def _entity_id(store: Storage, name: str, project: str = "proj") -> int:
    project_id = get_or_create_project_id(store.connection, project)
    entity_id = get_entity_id(store.connection, name, project_id)
    assert entity_id is not None
    return entity_id


def _vote_obs(store: Storage, name: str, content: str, times: int) -> None:
    step = 1 if times > 0 else -1
    for _ in range(abs(times)):
        store.observations.vote("proj", name, step, content=content)


def _insert_relation_row(store: Storage, project: str, relation: Relation) -> None:
    project_id = get_or_create_project_id(store.connection, project)
    source_id = get_entity_id(store.connection, relation.source, project_id)
    target_id = get_entity_id(store.connection, relation.target, project_id)
    assert source_id is not None
    assert target_id is not None
    relation_type_id = get_or_create_relation_type_id(store.connection, relation.relation_type)
    with store.connection.transaction():
        store.connection.write(
            "INSERT INTO relations (source_id, target_id, relation_type_id) VALUES (?, ?, ?)",
            (source_id, target_id, relation_type_id),
        )


class TestOrphans:
    def test_flags_non_exempt_entity_with_no_relations(self, store: Storage) -> None:
        store.entities.create("proj", [{"name": "task/lonely", "entityType": "task", "observations": ["o"]}])
        assert _names(audit_graph(store, "proj")["orphans"]) == {"task/lonely"}  # type: ignore[arg-type]

    def test_project_root_never_orphaned(self, store: Storage) -> None:
        store.entities.create("proj", [{"name": "project/proj", "entityType": "project", "observations": ["o"]}])
        assert audit_graph(store, "proj")["orphans"] == []

    def test_user_preferences_without_relation_is_orphaned(self, store: Storage) -> None:
        store.entities.create(
            "global",
            [
                {
                    "name": "user-preferences/x",
                    "entityType": "user-preferences",
                    "observations": ["o"],
                }
            ],
        )
        assert _names(audit_graph(store, "global")["orphans"]) == {"user-preferences/x"}  # type: ignore[arg-type]

    def test_related_entity_not_orphaned(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {"name": "feature/f", "entityType": "feature", "observations": ["o"]},
                {"name": "task/t", "entityType": "task", "observations": ["o"]},
            ],
        )
        store.relations.create("proj", [Relation("task/t", "feature/f", "implements")])
        assert audit_graph(store, "proj")["orphans"] == []

    def test_relation_to_soft_deleted_still_orphan(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {"name": "feature/f", "entityType": "feature", "observations": ["o"]},
                {"name": "task/t", "entityType": "task", "observations": ["o"]},
            ],
        )
        store.relations.create("proj", [Relation("task/t", "feature/f", "implements")])
        soft_delete_store(store, "proj", "feature/f")
        assert "task/t" in _names(audit_graph(store, "proj")["orphans"])  # type: ignore[arg-type]


class TestMisusedProjectType:
    def test_flags_project_type_with_wrong_name(self, store: Storage) -> None:
        store.entities.create("proj", [{"name": "auth_investigation", "entityType": "project", "observations": ["o"]}])
        assert _names(audit_graph(store, "proj")["misused_project_type"]) == {  # type: ignore[arg-type]
            "auth_investigation"
        }

    def test_correct_root_not_flagged(self, store: Storage) -> None:
        store.entities.create("proj", [{"name": "project/proj", "entityType": "project", "observations": ["o"]}])
        assert audit_graph(store, "proj")["misused_project_type"] == []


class TestUnprefixed:
    def test_flags_name_without_standard_prefix(self, store: Storage) -> None:
        store.entities.create("proj", [{"name": "RandomThing", "entityType": "task", "observations": ["o"]}])
        assert _names(audit_graph(store, "proj")["unprefixed"]) == {"RandomThing"}  # type: ignore[arg-type]

    def test_all_standard_prefixes_pass(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {"name": "feature/a", "entityType": "feature", "observations": ["o"]},
                {"name": "knowledge/b", "entityType": "knowledge", "observations": ["o"]},
            ],
        )
        assert audit_graph(store, "proj")["unprefixed"] == []


class TestGhostScopes:
    def test_flags_scope_with_zero_entities(self, store: Storage) -> None:
        get_or_create_project_id(store.connection, "ghost")
        store.entities.create("real", [{"name": "task/t", "entityType": "task", "observations": ["o"]}])
        assert "ghost" in audit_graph(store, None)["ghost_scopes"]  # type: ignore[operator]
        assert "real" not in audit_graph(store, None)["ghost_scopes"]  # type: ignore[operator]

    def test_scoped_audit_only_reports_that_scope(self, store: Storage) -> None:
        get_or_create_project_id(store.connection, "ghost")
        assert audit_graph(store, "ghost")["ghost_scopes"] == ["ghost"]
        store.entities.create("real", [{"name": "task/t", "entityType": "task", "observations": ["o"]}])
        assert audit_graph(store, "real")["ghost_scopes"] == []


class TestOversized:
    def test_resolved_task_over_three_obs_flagged(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {
                    "name": "task/big",
                    "entityType": "task",
                    "observations": ["a", "b", "c", "d"],
                    "status": "resolved",
                }
            ],
        )
        oversized = cast("list[dict[str, object]]", audit_graph(store, "proj")["oversized"])
        assert len(oversized) == 1
        finding = oversized[0]
        assert finding["name"] == "task/big"
        assert finding["entity_type"] == "task"
        assert finding["project"] == "proj"
        assert finding["count"] == 4
        assert finding["threshold"] == 3
        assert finding["status"] == "resolved"

    def test_unresolved_task_not_size_checked(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {
                    "name": "task/wip",
                    "entityType": "task",
                    "observations": ["a", "b", "c", "d", "e"],
                    "status": "in-progress",
                }
            ],
        )
        assert audit_graph(store, "proj")["oversized"] == []

    def test_feature_at_ceiling_not_flagged(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {
                    "name": "feature/f",
                    "entityType": "feature",
                    "observations": [str(i) for i in range(10)],
                }
            ],
        )
        assert audit_graph(store, "proj")["oversized"] == []


class TestRelationViolationsAndStarGraph:
    def test_task_belongs_to_project_is_violation_and_star(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {"name": "project/proj", "entityType": "project", "observations": ["o"]},
                {"name": "task/t", "entityType": "task", "observations": ["o"]},
            ],
        )
        _insert_relation_row(store, "proj", Relation("task/t", "project/proj", "belongs-to"))
        report = audit_graph(store, "proj")
        violations = cast("list[dict[str, object]]", report["relation_violations"])
        stars = cast("list[dict[str, object]]", report["star_graph_tasks"])
        assert [v["task"] for v in violations] == ["task/t"]
        assert [v["task"] for v in stars] == ["task/t"]

    def test_task_to_project_via_other_relation_is_star_not_violation(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {"name": "project/proj", "entityType": "project", "observations": ["o"]},
                {"name": "task/t", "entityType": "task", "observations": ["o"]},
            ],
        )
        _insert_relation_row(store, "proj", Relation("task/t", "project/proj", "relates-to"))
        report = audit_graph(store, "proj")
        assert report["relation_violations"] == []
        stars = cast("list[dict[str, object]]", report["star_graph_tasks"])
        assert [v["task"] for v in stars] == ["task/t"]

    def test_deleted_relation_is_not_reported(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {"name": "project/proj", "entityType": "project", "observations": ["o"]},
                {"name": "feature/f", "entityType": "feature", "observations": ["o"]},
                {"name": "task/t", "entityType": "task", "observations": ["o"]},
            ],
        )
        store.relations.create("proj", [Relation("task/t", "feature/f", "implements")])
        _insert_relation_row(store, "proj", Relation("task/t", "project/proj", "belongs-to"))
        store.relations.delete("proj", "task/t", "project/proj", "belongs-to")
        report = audit_graph(store, "proj")
        assert report["relation_violations"] == []
        assert report["star_graph_tasks"] == []

    def test_task_implements_feature_is_neither(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {"name": "feature/f", "entityType": "feature", "observations": ["o"]},
                {"name": "task/t", "entityType": "task", "observations": ["o"]},
            ],
        )
        store.relations.create("proj", [Relation("task/t", "feature/f", "implements")])
        report = audit_graph(store, "proj")
        assert report["relation_violations"] == []
        assert report["star_graph_tasks"] == []


class TestNegativeVotes:
    def test_strongly_downvoted_flagged(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {"name": "feature/f", "entityType": "feature", "observations": ["o"]},
                {"name": "task/t", "entityType": "task", "observations": ["o"]},
            ],
        )
        store.relations.create("proj", [Relation("task/t", "feature/f", "implements")])
        for _ in range(5):
            store.entities.vote("proj", "task/t", -1)
        flagged = audit_graph(store, "proj")["negative_vote_entities"]
        assert flagged == [{"name": "task/t", "entity_type": "task", "project": "proj", "vote_score": -5}]

    def test_mildly_downvoted_not_flagged(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {"name": "feature/f", "entityType": "feature", "observations": ["o"]},
                {"name": "task/t", "entityType": "task", "observations": ["o"]},
            ],
        )
        store.relations.create("proj", [Relation("task/t", "feature/f", "implements")])
        for _ in range(4):
            store.entities.vote("proj", "task/t", -1)
        assert audit_graph(store, "proj")["negative_vote_entities"] == []


class TestProjectScoping:
    def test_scoped_audit_excludes_other_projects(self, store: Storage) -> None:
        store.entities.create("a", [{"name": "orphan_a", "entityType": "task", "observations": ["o"]}])
        store.entities.create("b", [{"name": "orphan_b", "entityType": "task", "observations": ["o"]}])
        assert _names(audit_graph(store, "a")["orphans"]) == {"orphan_a"}  # type: ignore[arg-type]

    def test_all_projects_reports_project_on_each_finding(self, store: Storage) -> None:
        store.entities.create("a", [{"name": "orphan_a", "entityType": "task", "observations": ["o"]}])
        store.entities.create("b", [{"name": "orphan_b", "entityType": "task", "observations": ["o"]}])
        orphans = cast("list[dict[str, object]]", audit_graph(store, None)["orphans"])
        by_name = {f["name"]: f["project"] for f in orphans}
        assert by_name == {"orphan_a": "a", "orphan_b": "b"}


class TestProposePlan:
    def _plan(self, store: Storage, project: str | None) -> list[dict[str, object]]:
        return propose_plan(store, audit_graph(store, project))

    def test_oversized_trim_keeps_outcome_and_top_vote_deterministically(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {
                    "name": "task/big",
                    "entityType": "task",
                    "observations": ["low", "mid", "high", "RESOLVED: shipped"],
                    "status": "resolved",
                }
            ],
        )
        _vote_obs(store, "task/big", "high", 5)
        _vote_obs(store, "task/big", "mid", 2)

        by_content = {o.content: o.content_hash for o in store.observations.for_entity(_entity_id(store, "task/big"))}
        step = self._plan(store, "proj")[0]
        assert step["tool"] == "trim_observations_to_outcome"
        assert step["needs_review"] is True  # "low"/"mid" are distinct facts, not duplicates
        keep = set(step["arguments"]["keep_hashes"])  # type: ignore[index]
        assert by_content["RESOLVED: shipped"] in keep
        assert by_content["high"] in keep
        assert len(keep) <= 3

        again = self._plan(store, "proj")[0]
        assert again["arguments"]["keep_hashes"] == step["arguments"]["keep_hashes"]  # type: ignore[index]

    def test_trim_keeps_user_corrections_and_lessons_past_the_ceiling(self, store: Storage) -> None:
        protected = [
            "Correction: remote is public",
            "user corrected the claim",
            "User pushed back on a guess",
            "User decided to ship",
            "Decision: use WAL",
            "we decided to use WAL",
            "User chose option B",
            "Lesson: verify first",
        ]
        store.entities.create(
            "proj",
            [
                {
                    "name": "task/big",
                    "entityType": "task",
                    "observations": [*protected, "filler one", "filler two", "RESOLVED: done"],
                    "status": "resolved",
                }
            ],
        )

        by_content = {o.content: o.content_hash for o in store.observations.for_entity(_entity_id(store, "task/big"))}
        keep = set(self._plan(store, "proj")[0]["arguments"]["keep_hashes"])  # type: ignore[index]
        assert {by_content[text] for text in protected} <= keep
        assert by_content["filler one"] not in keep

    def test_trim_keeps_the_outcome_line_over_a_top_voted_fact(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {
                    "name": "task/big",
                    "entityType": "task",
                    "observations": ["Resolved: done", "Decision: WAL", "we decided on WAL", "fact a", "fact b"],
                    "status": "resolved",
                }
            ],
        )
        _vote_obs(store, "task/big", "fact a", 5)

        by_content = {o.content: o.content_hash for o in store.observations.for_entity(_entity_id(store, "task/big"))}
        keep = set(self._plan(store, "proj")[0]["arguments"]["keep_hashes"])  # type: ignore[index]
        assert by_content["Resolved: done"] in keep

    def test_no_trim_is_proposed_when_every_observation_has_user_provenance(self, store: Storage) -> None:
        entity = {"name": "task/big", "entityType": "task", "observations": list("abcd"), "status": "resolved"}
        store.entities.create("proj", [entity | {"provenance": "user"}])
        assert [s for s in self._plan(store, "proj") if s["tool"] == "trim_observations_to_outcome"] == []

    def test_trim_uses_full_observation_list_not_budgeted(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {
                    "name": "task/big",
                    "entityType": "task",
                    "observations": ["a", "b", "c", "RESOLVED: done"],
                    "status": "resolved",
                }
            ],
        )
        _vote_obs(store, "task/big", "RESOLVED: done", -3)

        by_content = {o.content: o.content_hash for o in store.observations.for_entity(_entity_id(store, "task/big"))}
        keep = set(self._plan(store, "proj")[0]["arguments"]["keep_hashes"])  # type: ignore[index]
        assert by_content["RESOLVED: done"] in keep

    def test_unprefixed_yields_prefixed_rename(self, store: Storage) -> None:
        store.entities.create("proj", [{"name": "foo", "entityType": "task", "observations": ["o"]}])
        step = next(s for s in self._plan(store, "proj") if s["tool"] == "rename_entity")
        assert step["arguments"] == {
            "project": "proj",
            "old_name": "foo",
            "new_name": "task/foo",
        }
        assert step["needs_review"] is False

    def test_ghost_scope_needs_review(self, store: Storage) -> None:
        get_or_create_project_id(store.connection, "ghost")
        step = next(s for s in self._plan(store, None) if s["tool"] == "delete_project")
        assert step["arguments"]["project"] == "ghost"  # type: ignore[index]
        assert step["needs_review"] is True

    def test_negative_vote_needs_review(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {"name": "feature/f", "entityType": "feature", "observations": ["o"]},
                {"name": "task/t", "entityType": "task", "observations": ["o"]},
            ],
        )
        store.relations.create("proj", [Relation("task/t", "feature/f", "implements")])
        for _ in range(5):
            store.entities.vote("proj", "task/t", -1)
        step = next(s for s in self._plan(store, "proj") if s["tool"] == "delete_entity")
        assert step["arguments"]["name"] == "task/t"  # type: ignore[index]
        assert step["needs_review"] is True

    def test_orphan_needs_review(self, store: Storage) -> None:
        store.entities.create("proj", [{"name": "task/lonely", "entityType": "task", "observations": ["o"]}])
        step = next(s for s in self._plan(store, "proj") if s["tool"] == "create_relations")
        assert step["arguments"]["relations"][0]["source"] == "task/lonely"  # type: ignore[index]
        assert step["needs_review"] is True

    def test_relation_violation_needs_review(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {"name": "project/proj", "entityType": "project", "observations": ["o"]},
                {"name": "task/t", "entityType": "task", "observations": ["o"]},
            ],
        )
        _insert_relation_row(store, "proj", Relation("task/t", "project/proj", "belongs-to"))
        steps = self._plan(store, "proj")
        assert any(s["needs_review"] and "implements" in json.dumps(s["arguments"]) for s in steps)

    def test_multiple_outcomes_yields_consider_split_not_trim(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {
                    "name": "task/multi",
                    "entityType": "task",
                    "observations": ["RESOLVED: a", "RESOLVED: b", "Decided: c", "Resolved: d"],
                    "status": "resolved",
                }
            ],
        )
        steps = self._plan(store, "proj")
        split = next(s for s in steps if s.get("action") == "consider_split")
        assert split["needs_review"] is True
        assert split["entity"] == "task/multi"
        assert "relation" in split["reason"]  # type: ignore[operator]
        assert not any(s.get("tool") == "trim_observations_to_outcome" for s in steps)

    def test_oversized_non_task_yields_review_not_trim(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {"name": "project/proj", "entityType": "project", "observations": ["o"]},
                {
                    "name": "feature/f",
                    "entityType": "feature",
                    "observations": [f"distinct fact number {chr(97 + i)}" for i in range(11)],
                },
            ],
        )
        store.relations.create("proj", [Relation("feature/f", "project/proj", "belongs-to")])
        steps = self._plan(store, "proj")
        review = next(s for s in steps if s.get("action") == "review_oversized")
        assert review["entity"] == "feature/f"
        assert review["needs_review"] is True
        assert not any(s.get("tool") == "trim_observations_to_outcome" for s in steps)

    def test_single_outcome_still_trims(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {
                    "name": "task/one",
                    "entityType": "task",
                    "observations": ["a", "b", "c", "RESOLVED: done"],
                    "status": "resolved",
                }
            ],
        )
        steps = self._plan(store, "proj")
        assert any(s.get("tool") == "trim_observations_to_outcome" for s in steps)
        assert not any(s.get("action") == "consider_split" for s in steps)

    def test_trim_dropping_a_distinct_fact_forces_review(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {
                    "name": "task/facts",
                    "entityType": "task",
                    "observations": [
                        "RESOLVED: shipped the graph-hygiene tools",
                        "relation rows key on entity.id not name, so rename needed no repointing",
                        "relation-requirement invariant confirmed intact by all 5 capabilities",
                        "minor filler detail",
                    ],
                    "status": "resolved",
                }
            ],
        )
        step = next(s for s in self._plan(store, "proj") if s.get("tool") == "trim_observations_to_outcome")
        assert step["needs_review"] is True

    def test_trim_always_needs_review(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {
                    "name": "task/many",
                    "entityType": "task",
                    "observations": ["RESOLVED: shipped", "alpha detail", "bravo detail", "charlie detail"],
                    "status": "resolved",
                }
            ],
        )
        step = next(s for s in self._plan(store, "proj") if s.get("tool") == "trim_observations_to_outcome")
        assert step["needs_review"] is True

    def test_near_duplicates_merge_instead_of_trim(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {
                    "name": "task/dupes",
                    "entityType": "task",
                    "observations": [
                        "RESOLVED: shipped the graph-hygiene tools",
                        "shipped the graph-hygiene tools",
                        "graph-hygiene tools",
                        "hygiene tools",
                    ],
                    "status": "resolved",
                }
            ],
        )
        steps = self._plan(store, "proj")
        by_content = {o.content: o.content_hash for o in store.observations.for_entity(_entity_id(store, "task/dupes"))}
        merges = [s for s in steps if s.get("tool") == "merge_observations"]
        assert {m["arguments"]["sourceHash"] for m in merges} == {  # type: ignore[index]
            by_content["shipped the graph-hygiene tools"],
            by_content["graph-hygiene tools"],
            by_content["hygiene tools"],
        }
        assert {m["arguments"]["targetHash"] for m in merges} == {  # type: ignore[index]
            by_content["RESOLVED: shipped the graph-hygiene tools"]
        }
        assert all(m["needs_review"] is True for m in merges)
        assert not any(s.get("tool") == "trim_observations_to_outcome" for s in steps)

    def test_merges_come_before_the_trim_so_absorbed_sources_are_still_live(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {
                    "name": "task/both",
                    "entityType": "task",
                    "observations": ["alpha detail", "alpha detail extended", "beta", "gamma", "RESOLVED: done"],
                    "status": "resolved",
                }
            ],
        )
        tools = [s.get("tool") for s in self._plan(store, "proj")]
        assert tools.index("merge_observations") < tools.index("trim_observations_to_outcome")

    def test_observation_merge_runs_on_non_oversized_entity(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [{"name": "feature/f", "entityType": "feature", "observations": ["Uses WAL mode", "uses wal mode always"]}],
        )
        by_content = {o.content: o.content_hash for o in store.observations.for_entity(_entity_id(store, "feature/f"))}
        step = next(s for s in self._plan(store, "proj") if s.get("tool") == "merge_observations")
        assert step["arguments"] == {
            "project": "proj",
            "entityName": "feature/f",
            "sourceHash": by_content["Uses WAL mode"],
            "targetHash": by_content["uses wal mode always"],
        }
        assert step["needs_review"] is True

    def test_unprefixed_with_existing_prefixed_twin_merges(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {"name": "foo", "entityType": "task", "observations": ["o"]},
                {"name": "task/foo", "entityType": "task", "observations": ["p"]},
            ],
        )
        step = next(s for s in self._plan(store, "proj") if s.get("tool") == "merge_entities")
        assert step["arguments"] == {"project": "proj", "source": "foo", "target": "task/foo"}
        assert step["needs_review"] is False

    @pytest.mark.parametrize("retire", ["archive", "soft_delete"])
    def test_unusable_prefixed_twin_needs_review(self, store: Storage, retire: str) -> None:
        store.entities.create(
            "proj",
            [
                {"name": "foo", "entityType": "task", "observations": ["o"]},
                {"name": "task/foo", "entityType": "task", "observations": ["p"], "status": "resolved"},
            ],
        )
        if retire == "archive":
            store.entities.set_status("proj", "task/foo", "archived")
        else:
            soft_delete_store(store, "proj", "task/foo")
        steps = self._plan(store, "proj")
        assert [s["needs_review"] for s in steps if s.get("tool") in {"merge_entities", "rename_entity"}] == [True]

    def test_orphan_feature_relinks_to_project_root(self, store: Storage) -> None:
        store.entities.create(
            "proj",
            [
                {"name": "project/proj", "entityType": "project", "observations": ["o"]},
                {"name": "feature/f", "entityType": "feature", "observations": ["o"]},
            ],
        )
        (step,) = (s for s in self._plan(store, "proj") if s.get("tool") == "create_relations")
        assert (step["arguments"]["relations"][0]["target"], step["needs_review"]) == ("project/proj", False)  # type: ignore[index]


def _stale_task(store: Storage, *, days: int = 200, provenance: str = "observed", text: str = "x") -> None:
    task = {"name": "task/old", "entityType": "task", "observations": [text], "status": "planned"}
    store.entities.create("proj", [task | {"provenance": provenance}])
    with store.connection.transaction():
        store.connection.write(f"UPDATE entities SET updated_at = datetime('now', '-{days} days')")


def _review(store: Storage) -> list[dict[str, object]]:
    return [s for s in propose_plan(store, audit_graph(store, "proj")) if s.get("action") == "review_stale_task"]


class TestStalePlannedTasks:
    def test_suggests_archiving_a_stale_planned_task(self, store: Storage) -> None:
        _stale_task(store)

        [step] = _review(store)
        assert (step["entity"], step["suggest"], step["needs_review"]) == ("task/old", "archive", True)

    @pytest.mark.parametrize(("predecessor_status", "steps"), [("planned", 0), ("resolved", 1)])
    def test_skips_a_task_only_while_a_predecessor_is_open(
        self, store: Storage, predecessor_status: str, steps: int
    ) -> None:
        _stale_task(store)
        store.entities.create(
            "proj", [{"name": "task/first", "entityType": "task", "observations": ["x"], "status": predecessor_status}]
        )
        store.relations.create("proj", [Relation(source="task/old", target="task/first", relation_type="depends-on")])

        assert len(_review(store)) == steps

    def test_suggests_keeping_a_task_the_user_asked_for(self, store: Storage) -> None:
        _stale_task(store, provenance="user")

        assert [s["suggest"] for s in _review(store)] == ["keep"]

    def test_suggests_keeping_an_upvoted_task(self, store: Storage) -> None:
        _stale_task(store)
        store.entities.vote("proj", "task/old", 1)

        assert [s["suggest"] for s in _review(store)] == ["keep"]

    @pytest.mark.parametrize(
        ("state", "suggest"),
        [
            ("closed not_planned", "archive"),
            ("closed completed", "resolve"),
            ("open ", "keep"),
            ("closed ", "keep"),
            ("", "keep"),
        ],
    )
    def test_suggests_by_the_state_of_the_issue_it_names(
        self, store: Storage, monkeypatch: pytest.MonkeyPatch, state: str, suggest: str
    ) -> None:
        monkeypatch.setattr(github_issues, "_gh", lambda *_: state)
        _stale_task(store, text="Tracked in acme/prompts#7.")

        [step] = _review(store)
        assert (step["suggest"], "acme/prompts#7" in cast("str", step["reason"])) == (suggest, True)

    def test_keeps_a_user_task_without_reading_its_issue(self, store: Storage, monkeypatch: pytest.MonkeyPatch) -> None:
        calls: list[tuple[str, ...]] = []
        monkeypatch.setattr(github_issues, "_gh", lambda *args: calls.append(args) or "closed not_planned")
        _stale_task(store, provenance="user", text="Tracked in acme/prompts#7.")

        assert ([s["suggest"] for s in _review(store)], calls) == (["keep"], [])

    def test_ignores_an_issue_after_a_reference_word(self, store: Storage, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(github_issues, "_gh", lambda *_: "open ")
        _stale_task(store, text="See acme/prompts#7.")

        assert [s["suggest"] for s in _review(store)] == ["archive"]

    def test_skips_a_task_inside_the_planned_window(self, store: Storage) -> None:
        _stale_task(store, days=100)

        assert _review(store) == []

    def test_skips_a_task_a_live_entity_relates_to(self, store: Storage) -> None:
        _stale_task(store)
        store.entities.create("proj", [{"name": "feature/f", "entityType": "feature", "observations": ["x"]}])
        store.relations.create("proj", [Relation("feature/f", "task/old", "relates-to")])

        assert _review(store) == []


def _seed_labelled(store: Storage, *rows: tuple[str, str | None, str]) -> None:
    """Store each (content, provenance, created_at) row on task/labels, bypassing the write-time strip."""
    store.entities.create("proj", [{"name": "task/labels", "entityType": "task", "observations": ["seed"]}])
    entity_id = _entity_id(store, "task/labels")
    with store.connection.transaction():
        store.connection.write("DELETE FROM observations WHERE entity_id = ?", (entity_id,))
        for content, provenance, created_at in rows:
            store.connection.write(
                "INSERT INTO observations (entity_id, content, content_hash, provenance, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (entity_id, content, hash_observation(content), provenance, created_at),
            )


def _contents(store: Storage) -> set[str]:
    return {o.content for o in store.reads.get_entity("proj", "task/labels").observations}


class TestRedundantLabels:
    def test_audit_lists_labels_that_repeat_the_date_or_provenance(self, store: Storage) -> None:
        _seed_labelled(
            store,
            ("User decision on 26 Nov: Use uv", "user", "2026-11-26 10:00:00"),
            ("Design preference (26 Nov): dark mode", None, "2026-11-26 10:00:00"),
            ("2026-11-20 11:14Z: deploy ran", "observed", "2026-11-20 11:14:00"),
            ("Observed: cache is cold", "observed", "2026-11-26 10:00:00"),
            ("Observed: tests are slow", "inferred", "2026-11-26 10:00:00"),
            ("The cert expires 2027-01-01", "observed", "2026-11-26 10:00:00"),
            ("User wants dark mode, not light", "user", "2026-11-26 10:00:00"),
            ("User decision, not a guess - keep it", "user", "2026-11-26 10:00:00"),
            ("Observed - the cache was cold", "observed", "2026-11-26 10:00:00"),
            ("5 mayday: drill plan", None, "2026-11-26 10:00:00"),
            ("User prefers tabs", "user", "2026-11-26 10:00:00"),
        )

        report = api._audit(store, {"project": "proj", "plan": False})

        assert {f["cleaned"] for f in report["redundant_labels"]} == {
            "Use uv",
            "Design preference: dark mode",
            "deploy ran",
            "cache is cold",
        }
        assert report["review_labels"] == []

    def test_a_date_other_than_the_creation_day_needs_review(self, store: Storage) -> None:
        _seed_labelled(store, ("2026-01-05: kickoff", None, "2026-11-26 10:00:00"))

        report = api._audit(store, {"project": "proj", "plan": False})

        assert report["redundant_labels"] == []
        assert [f["cleaned"] for f in report["review_labels"]] == ["kickoff"]

    def test_a_label_whose_cleaned_text_already_exists_needs_a_reviewed_merge(
        self, store: Storage, caplog: pytest.LogCaptureFixture
    ) -> None:
        _seed_labelled(
            store,
            ("Observed: X is slow", "observed", "2026-11-26 10:00:00"),
            ("X is slow", "observed", "2026-11-26 10:00:00"),
        )

        steps = api._audit(store, {"project": "proj", "plan": True})["steps"]
        applied = api._audit(store, {"project": "proj", "plan": False, "apply": True})["applied"]

        assert [(s["tool"], s["arguments"], s["needs_review"]) for s in steps if "Hash" in str(s["arguments"])] == [
            (
                "merge_observations",
                {
                    "project": "proj",
                    "entityName": "task/labels",
                    "sourceHash": hash_observation("Observed: X is slow"),
                    "targetHash": hash_observation("X is slow"),
                },
                True,
            )
        ]
        assert applied == []
        assert "skipped safe plan step" not in caplog.text
        assert api._audit(store, {"project": "proj", "plan": False})["redundant_labels"] == []

    def test_a_label_on_a_status_line_is_not_reported(self, store: Storage) -> None:
        _seed_labelled(store, ("2026-11-26: status: done", None, "2026-11-26 10:00:00"))

        report = api._audit(store, {"project": "proj", "plan": False})

        assert report["redundant_labels"] == report["review_labels"] == []

    def test_plan_emits_one_edit_step_per_label(self, store: Storage) -> None:
        _seed_labelled(
            store,
            ("Observed: cache is cold", "observed", "2026-11-26 10:00:00"),
            ("2026-01-05: kickoff", None, "2026-11-26 10:00:00"),
        )

        steps = api._audit(store, {"project": "proj", "plan": True})["steps"]

        assert [(s["arguments"]["newText"], s["needs_review"]) for s in steps if s["tool"] == "edit_observation"] == [
            ("cache is cold", False),
            ("kickoff", True),
        ]

    def test_apply_rewrites_safe_labels_in_place_and_is_idempotent(self, store: Storage) -> None:
        _seed_labelled(
            store,
            ("User decision on 26 Nov: Use uv", "user", "2026-11-26 10:00:00"),
            ("2026-01-05: kickoff", None, "2026-11-26 10:00:00"),
        )
        _vote_obs(store, "task/labels", "User decision on 26 Nov: Use uv", 2)

        applied = api._audit(store, {"project": "proj", "plan": False, "apply": True})["applied"]
        again = api._audit(store, {"project": "proj", "plan": False, "apply": True})["applied"]

        assert applied == ["[proj/task/labels] - relabelled observation: Use uv (auto)"]
        assert again == []
        assert _contents(store) == {"Use uv", "2026-01-05: kickoff"}
        assert {o.content: o.vote_score for o in store.reads.get_entity("proj", "task/labels").observations}[
            "Use uv"
        ] == 2
        assert api._audit(store, {"project": "proj", "plan": False})["redundant_labels"] == []


class TestAuditCommand:
    def test_apply_runs_safe_steps_and_archives_only_the_scoped_project(
        self, live_server: None, capsys: pytest.CaptureFixture[str]
    ) -> None:
        db = server._get_db()
        for project in ("proj", "other"):
            db.entities.create(
                project, [{"name": "task/old", "entityType": "task", "observations": ["o"], "status": "resolved"}]
            )
        db.entities.create("proj", [{"name": "Plain", "entityType": "task", "observations": ["o"]}])
        with db.connection.transaction():
            db.connection.write("UPDATE entities SET updated_at = datetime('now', '-400 days') WHERE name = 'task/old'")

        cli._cmd_audit(cli.argparse.Namespace(project="proj", all_projects=False, propose_plan=False, apply=True))

        payload = json.loads(capsys.readouterr().out)
        assert len(payload["applied"]) == 2
        assert db.reads.get_entity("other", "task/old").status == "resolved"

    def test_api_audit_defaults_apply_to_off(self, store: Storage) -> None:
        assert api._audit(store, {"project": "proj", "plan": False})["project"] == "proj"

    def test_prints_the_report_for_the_scope(self, api: FakeApi, capsys: pytest.CaptureFixture[str]) -> None:
        api.results["audit"] = {"project": "proj", "orphans": []}

        cli._cmd_audit(cli.argparse.Namespace(project="proj", all_projects=False, propose_plan=False, apply=False))

        assert api.calls == [("audit", {"project": "proj", "plan": False, "apply": False})]
        assert json.loads(capsys.readouterr().out)["project"] == "proj"

    def test_propose_plan_asks_for_all_projects_plan(self, api: FakeApi) -> None:
        api.results["audit"] = {"steps": []}

        cli._cmd_audit(cli.argparse.Namespace(project=None, all_projects=True, propose_plan=True, apply=False))

        assert api.calls == [("audit", {"project": None, "plan": True, "apply": False})]

    def test_parser_requires_a_scope(self) -> None:
        parser = cli._build_parser()
        with pytest.raises(SystemExit):
            parser.parse_args(["utils", "audit"])
