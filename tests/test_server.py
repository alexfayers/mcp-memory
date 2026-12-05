"""Tests for server-level logic."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
import contextlib
from pathlib import Path
import threading
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, ClassVar
from unittest.mock import MagicMock

import pytest
import uvicorn

from mcp_memory import dream, semantic, server
from mcp_memory.config import get_max_observation_chars
from mcp_memory.models import Relation
from mcp_memory.path_resolver import normalize_path
from mcp_memory.server import _GLOBAL_PROJECT, _ensure_project_root, _validate_and_extract_relations
from mcp_memory.storage import open_writable
from mcp_memory.storage.pure.rows import hash_observation
from tests import obs_contents, soft_delete_store

if TYPE_CHECKING:
    from collections.abc import Callable

    from mcp_memory.storage import Storage


@pytest.fixture
def server_db(tmp_path: Path) -> Iterator[Storage]:
    """Point the server's module-level db singleton at a fresh database."""
    manager = open_writable(tmp_path / "server.db")
    original = server._db
    server._db = manager
    yield manager
    server._db = original


class _StructuredTools:
    """Server tools called directly, each returning its structured content, or ``{"error": text}`` on a tool error."""

    def __getattr__(self, name: str) -> Callable[..., Any]:
        tool = getattr(server, name)

        def call(*args: Any, **kwargs: Any) -> Any:
            result = tool(*args, **kwargs)
            return {"error": result.content[0].text} if result.is_error else result.structured_content

        return call


tools = _StructuredTools()


class TestEnsureProjectRoot:
    def test_creates_root_entity(self, store: Storage) -> None:
        _ensure_project_root(store, "my-project")
        entity = store.reads.get_entity("my-project", "project/my-project")
        assert entity.entity_type == "project"

    def test_idempotent(self, store: Storage) -> None:
        _ensure_project_root(store, "my-project")
        _ensure_project_root(store, "my-project")
        entity = store.reads.get_entity("my-project", "project/my-project")
        assert entity.entity_type == "project"

    def test_concurrent_callers_both_succeed(self, store: Storage, monkeypatch: pytest.MonkeyPatch) -> None:
        both_saw_no_root = threading.Barrier(2, timeout=0.5)
        get_entity = store.reads.get_entity

        def get_entity_then_wait(*args: Any, **kwargs: Any) -> Any:
            try:
                return get_entity(*args, **kwargs)
            except ValueError:
                with contextlib.suppress(threading.BrokenBarrierError):
                    both_saw_no_root.wait()
                raise

        monkeypatch.setattr(store.reads, "get_entity", get_entity_then_wait)
        with ThreadPoolExecutor(2) as pool:
            futures = [pool.submit(_ensure_project_root, store, "my-project") for _ in range(2)]
        for future in futures:
            future.result()

    def test_skips_global(self, store: Storage) -> None:
        _ensure_project_root(store, "global")
        with pytest.raises(ValueError, match="not found"):
            store.reads.get_entity("global", "project/global")


class TestValidateEntityTypes:
    def test_rejects_invalid_type(self) -> None:
        with pytest.raises(ValueError, match="Invalid entity type"):
            _validate_and_extract_relations("proj", [{"name": "x", "entityType": "changelog", "observations": []}])

    def test_user_preferences_requires_relation(self) -> None:
        with pytest.raises(ValueError, match=r"requires at least one relation.*inline"):
            _validate_and_extract_relations(
                "proj",
                [
                    {
                        "name": "user-preferences/x",
                        "entityType": "user-preferences",
                        "observations": [],
                    }
                ],
            )

    @pytest.mark.parametrize(
        ("entity_type", "hint"),
        [("task", r"'implements'.*create_entities call"), ("feature", r"part-of.*project/<project>")],
    )
    def test_relation_error_says_what_to_link_to(self, entity_type: str, hint: str) -> None:
        entity = {"name": f"{entity_type}/x", "entityType": entity_type, "observations": []}
        with pytest.raises(ValueError, match=hint):
            _validate_and_extract_relations("proj", [entity])

    def test_pattern_requires_relation(self) -> None:
        with pytest.raises(ValueError, match=r"requires at least one relation.*inline"):
            _validate_and_extract_relations(
                "proj", [{"name": "pattern/x", "entityType": "pattern", "observations": []}]
            )

    def test_pattern_with_relation_accepted(self) -> None:
        result = _validate_and_extract_relations(
            "proj",
            [
                {
                    "name": "pattern/x",
                    "entityType": "pattern",
                    "observations": [],
                    "relations": [{"target": "project/foo", "type": "used-in"}],
                }
            ],
        )
        assert len(result) == 1

    def test_rejects_name_without_type_prefix(self) -> None:
        with pytest.raises(ValueError, match="must start with"):
            _validate_and_extract_relations(
                "proj",
                [
                    {
                        "name": "my-task",
                        "entityType": "task",
                        "observations": ["o"],
                        "relations": [{"target": "project/proj", "type": "belongs-to"}],
                    }
                ],
            )

    def test_rejects_wrong_type_prefix(self) -> None:
        with pytest.raises(ValueError, match="must start with"):
            _validate_and_extract_relations(
                "proj",
                [
                    {
                        "name": "feature/x",
                        "entityType": "task",
                        "observations": ["o"],
                        "relations": [{"target": "project/proj", "type": "belongs-to"}],
                    }
                ],
            )

    def test_accepts_correct_prefix(self) -> None:
        result = _validate_and_extract_relations(
            "proj",
            [
                {
                    "name": "task/x",
                    "entityType": "task",
                    "observations": ["o"],
                    "relations": [{"target": "project/proj", "type": "belongs-to"}],
                }
            ],
        )
        assert len(result) == 1

    def test_rejects_empty_name(self) -> None:
        with pytest.raises(ValueError, match="must start with"):
            _validate_and_extract_relations(
                "proj",
                [
                    {
                        "name": "",
                        "entityType": "task",
                        "observations": ["o"],
                        "relations": [{"target": "project/proj", "type": "belongs-to"}],
                    }
                ],
            )

    def test_bare_prefix_accepted(self) -> None:
        result = _validate_and_extract_relations(
            "proj",
            [
                {
                    "name": "task/",
                    "entityType": "task",
                    "observations": ["o"],
                    "relations": [{"target": "project/proj", "type": "belongs-to"}],
                }
            ],
        )
        assert len(result) == 1

    def test_rejects_misnamed_project_entity(self) -> None:
        """A second/mis-named project entity is rejected: closes the entityType=project loophole."""
        with pytest.raises(ValueError, match="project/proj"):
            _validate_and_extract_relations(
                "proj", [{"name": "project/wrong", "entityType": "project", "observations": ["o"]}]
            )

    def test_accepts_matching_project_root(self) -> None:
        result = _validate_and_extract_relations(
            "proj", [{"name": "project/proj", "entityType": "project", "observations": ["o"]}]
        )
        assert result == []


class TestScopeUniqueness:
    def test_rejects_project_entity_in_global_if_exists_in_project(self, store: Storage) -> None:
        entity: list[dict[str, object]] = [{"name": "task/abc", "entityType": "task", "observations": ["x"]}]
        store.entities.create("my-proj", entity)
        assert store.entities.exists_in("task/abc", "my-proj")
        conflict = store.entities.exists_outside("task/abc", _GLOBAL_PROJECT)
        assert conflict == "my-proj"

    def test_allows_same_name_in_two_project_scopes(self, store: Storage) -> None:
        entity: list[dict[str, object]] = [{"name": "task/abc", "entityType": "task", "observations": ["x"]}]
        store.entities.create("proj-a", entity)
        assert store.entities.exists_outside("task/abc", "proj-b") == "proj-a"
        # But the check only applies to global, so proj-b should be allowed
        assert not store.entities.exists_in("task/abc", _GLOBAL_PROJECT)


class TestRelationTypeValidation:
    def test_normalizes_variant_relation_type(self) -> None:
        result = _validate_and_extract_relations(
            "proj",
            [
                {
                    "name": "task/t",
                    "entityType": "task",
                    "observations": ["obs"],
                    "relations": [{"target": "project/foo", "type": "related_to"}],
                }
            ],
        )
        assert result[0].relation_type == "relates-to"

    def test_collapses_long_tail_relation_type(self) -> None:
        result = _validate_and_extract_relations(
            "proj",
            [
                {
                    "name": "task/t",
                    "entityType": "task",
                    "observations": ["obs"],
                    "relations": [{"target": "project/foo", "type": "extends"}],
                }
            ],
        )
        assert result[0].relation_type == "implements"

    def test_rejects_unknown_relation_type(self) -> None:
        with pytest.raises(ValueError, match="Invalid relation type"):
            _validate_and_extract_relations(
                "proj",
                [
                    {
                        "name": "task/t",
                        "entityType": "task",
                        "observations": ["obs"],
                        "relations": [{"target": "project/foo", "type": "frobnicates"}],
                    }
                ],
            )


class TestRelationTypeWarnings:
    def _seed_nonconforming(self, db: Storage) -> None:
        db.entities.create(
            "proj",
            [
                {"name": "a", "entityType": "task", "observations": ["x"]},
                {"name": "b", "entityType": "project", "observations": ["y"]},
            ],
        )
        with db.connection.transaction():
            db.connection.write("INSERT OR IGNORE INTO relation_types (name) VALUES ('legacy_thing')")
            src = db.connection.query_one("SELECT id FROM entities WHERE name = 'a'")[0]
            tgt = db.connection.query_one("SELECT id FROM entities WHERE name = 'b'")[0]
            type_id = db.connection.query_one("SELECT id FROM relation_types WHERE name = 'legacy_thing'")[0]
            db.connection.write(
                "INSERT INTO relations (source_id, target_id, relation_type_id) VALUES (?, ?, ?)",
                (src, tgt, type_id),
            )

    def test_warning_present_for_nonconforming(self, server_db: Storage) -> None:
        self._seed_nonconforming(server_db)
        result = tools.get_entity_with_relations("proj", "a")
        assert "legacy_thing" in result["relationTypeWarnings"]

    def test_warning_present_for_grouped_all_projects_search(self, server_db: Storage) -> None:
        self._seed_nonconforming(server_db)
        result = tools.search_all_projects("x")
        assert "legacy_thing" in result["relationTypeWarnings"]

    def test_no_warning_for_clean_data(self, server_db: Storage) -> None:
        server_db.entities.create(
            "proj",
            [
                {"name": "a", "entityType": "feature", "observations": ["x"]},
                {"name": "b", "entityType": "project", "observations": ["y"]},
            ],
        )
        server_db.relations.create("proj", [Relation(source="a", target="b", relation_type="belongs-to")])
        result = tools.get_entity_with_relations("proj", "a")
        assert "relationTypeWarnings" not in result


class TestLinkNote:
    def test_create_entities_notes_a_task_without_a_feature_and_a_feature_without_a_project(
        self, server_db: Storage
    ) -> None:
        root = {"target": "project/proj", "type": "relates-to"}
        result = tools.create_entities(
            "proj",
            [
                {"name": "task/a", "entityType": "task", "observations": ["x"], "relations": [root]},
                {"name": "feature/proj/b", "entityType": "feature", "observations": ["x"], "relations": [root]},
            ],
        )
        hint = result["linkHint"]
        positions = [hint.index(part) for part in ("task/a: ", "'implements'", "feature/proj/b: ", "part-of")]
        assert positions == sorted(positions)

    def test_create_relations_notes_a_task_until_it_implements_a_feature(self, server_db: Storage) -> None:
        server_db.entities.create(
            "proj",
            [
                {"name": "task/a", "entityType": "task", "observations": ["x"]},
                {"name": "feature/proj/b", "entityType": "feature", "observations": ["x"]},
            ],
        )
        relates = {"source": "task/a", "target": "feature/proj/b", "type": "relates-to"}
        assert "task/a" in tools.create_relations("proj", [relates])["linkHint"]
        implements = {**relates, "type": "implements"}
        assert "linkHint" not in tools.create_relations("proj", [implements])


class TestCreateRelationsDescription:
    def test_links_a_feature_part_of_its_project_and_a_task_implements_its_feature(self) -> None:
        tool = next(t for t in asyncio.run(server.mcp.list_tools()) if t.name == "create_relations")
        description = tool.description or ""
        assert "task implements feature" in description
        assert "feature part-of project" in description
        assert "belongs-to" not in description


class TestGetEntityWithRelationsFilters:
    def _seed(self, server_db: Storage) -> None:
        server_db.entities.create(
            "proj",
            [
                {"name": "a", "entityType": "feature", "observations": ["x"]},
                {"name": "b", "entityType": "project", "observations": ["y"]},
                {"name": "c", "entityType": "feature", "observations": ["z"]},
            ],
        )
        server_db.relations.create(
            "proj",
            [
                Relation(source="a", target="b", relation_type="belongs-to"),
                Relation(source="a", target="c", relation_type="implements"),
            ],
        )

    def test_filter_by_entity_type(self, server_db: Storage) -> None:
        self._seed(server_db)
        result = tools.get_entity_with_relations("proj", "a", entityType="project")
        related_names = {e["name"] for e in result["relatedEntities"]}
        assert related_names == {"b"}

    def test_filter_by_relation_type(self, server_db: Storage) -> None:
        self._seed(server_db)
        result = tools.get_entity_with_relations("proj", "a", relationType="implements")
        assert result["relations"] == ["a implements c"]


class TestInlineRelations:
    def test_auto_fills_source_from_entity_name(self) -> None:
        result = _validate_and_extract_relations(
            "proj",
            [
                {
                    "name": "task/my-task",
                    "entityType": "task",
                    "observations": ["obs"],
                    "relations": [{"target": "project/foo", "type": "belongs-to"}],
                }
            ],
        )
        assert len(result) == 1
        assert result[0].source == "task/my-task"
        assert result[0].target == "project/foo"
        assert result[0].relation_type == "belongs-to"

    def test_explicit_source_preserved(self) -> None:
        result = _validate_and_extract_relations(
            "proj",
            [
                {
                    "name": "task/my-task",
                    "entityType": "task",
                    "observations": ["obs"],
                    "relations": [{"source": "other/entity", "target": "project/foo", "type": "belongs-to"}],
                }
            ],
        )
        assert result[0].source == "other/entity"

    def test_multiple_relations(self) -> None:
        result = _validate_and_extract_relations(
            "proj",
            [
                {
                    "name": "task/t",
                    "entityType": "task",
                    "observations": ["obs"],
                    "relations": [
                        {"target": "project/a", "type": "belongs-to"},
                        {"target": "feature/b", "type": "implements"},
                    ],
                }
            ],
        )
        assert len(result) == 2
        assert all(r.source == "task/t" for r in result)

    def test_accepts_relation_type_key(self) -> None:
        result = _validate_and_extract_relations(
            "proj",
            [
                {
                    "name": "task/t",
                    "entityType": "task",
                    "observations": ["obs"],
                    "relations": [
                        {"target": "project/a", "relation_type": "belongs-to"},
                    ],
                }
            ],
        )
        assert len(result) == 1
        assert result[0].relation_type == "belongs-to"

    def test_type_key_takes_precedence_over_relation_type(self) -> None:
        result = _validate_and_extract_relations(
            "proj",
            [
                {
                    "name": "task/t",
                    "entityType": "task",
                    "observations": ["obs"],
                    "relations": [
                        {
                            "target": "project/a",
                            "type": "implements",
                            "relation_type": "belongs-to",
                        },
                    ],
                }
            ],
        )
        assert result[0].relation_type == "implements"

    def test_missing_type_key_names_expected_and_received_keys(self) -> None:
        with pytest.raises(ValueError, match=r"needs keys target, type, got keys target"):
            _validate_and_extract_relations(
                "proj",
                [
                    {
                        "name": "task/t",
                        "entityType": "task",
                        "observations": ["obs"],
                        "relations": [{"target": "project/a"}],
                    }
                ],
            )


class TestCreateEntitiesAtomicity:
    def test_missing_relation_target_leaves_no_entity(self, server_db: Storage) -> None:
        result = tools.create_entities(
            "proj",
            [
                {
                    "name": "task/t",
                    "entityType": "task",
                    "observations": ["obs"],
                    "relations": [{"target": "feature/missing", "type": "belongs-to"}],
                }
            ],
        )
        assert "not found" in result["error"]
        assert not server_db.entities.exists_in("task/t", "proj")

    def test_missing_relation_target_rolls_back_earlier_entities_in_batch(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "feature/f", "entityType": "feature", "observations": ["a"]}])
        result = tools.create_entities(
            "proj",
            [
                {
                    "name": "task/ok",
                    "entityType": "task",
                    "observations": ["obs"],
                    "relations": [{"target": "feature/f", "type": "belongs-to"}],
                },
                {
                    "name": "task/bad",
                    "entityType": "task",
                    "observations": ["obs"],
                    "relations": [{"target": "feature/missing", "type": "belongs-to"}],
                },
            ],
        )
        assert "not found" in result["error"]
        assert not server_db.entities.exists_in("task/ok", "proj")
        assert not server_db.entities.exists_in("task/bad", "proj")


class TestCreateEntitiesLocation:
    @staticmethod
    def _create(location: str) -> dict[str, str]:
        return tools.create_entities(
            "proj",
            [
                {
                    "name": "knowledge/k",
                    "entityType": "knowledge",
                    "observations": ["obs"],
                    "relations": [{"target": "project/proj", "type": "relates-to"}],
                    "location": location,
                }
            ],
        )

    @staticmethod
    def _stored_location(store: Storage) -> str | None:
        row = store.connection.query_one("SELECT location FROM entities WHERE name = 'knowledge/k'")
        return None if row is None else row["location"]

    def test_location_inside_the_written_scope_is_silent(self, server_db: Storage, tmp_path: Path) -> None:
        server_db.projects.set_paths("proj", [str(tmp_path)])
        result = self._create(str(tmp_path / "src"))
        assert "scopeWarning" not in result
        assert self._stored_location(server_db) == normalize_path(str(tmp_path / "src"))

    def test_location_of_another_scope_warns_and_keeps_the_requested_scope(
        self, server_db: Storage, tmp_path: Path
    ) -> None:
        server_db.projects.set_paths("other", [str(tmp_path)])
        result = self._create(str(tmp_path / "src"))
        assert "'other'" in result["scopeWarning"]
        assert "knowledge/k" in result["scopeWarning"]
        assert server_db.entities.exists_in("knowledge/k", "proj")
        assert not server_db.entities.exists_in("knowledge/k", "other")

    def test_location_outside_every_registered_path_is_silent(self, server_db: Storage, tmp_path: Path) -> None:
        result = self._create(str(tmp_path))
        assert "scopeWarning" not in result
        assert self._stored_location(server_db) == normalize_path(str(tmp_path))

    def test_relative_location_is_rejected(self, server_db: Storage) -> None:
        assert "absolute" in self._create("src/app")["error"]
        assert not server_db.entities.exists_in("knowledge/k", "proj")

    def test_home_relative_location_is_accepted(self, server_db: Storage) -> None:
        assert "error" not in self._create("~/repo")
        assert self._stored_location(server_db) == normalize_path("~/repo")

    def test_location_is_stored_normalised(self, server_db: Storage, tmp_path: Path) -> None:
        (tmp_path / "real").mkdir()
        (tmp_path / "link").symlink_to(tmp_path / "real")
        self._create(f"{tmp_path}/link/")
        assert self._stored_location(server_db) == normalize_path(str(tmp_path / "real"))

    def test_non_string_location_is_rejected(self, server_db: Storage) -> None:
        assert "location" in self._create(5)["error"]  # type: ignore[arg-type]
        assert not server_db.entities.exists_in("knowledge/k", "proj")


class TestRuntimePolicyErrors:
    def test_create_relations_returns_error_for_task_project_belongs_to(self, server_db: Storage) -> None:
        server_db.entities.create(
            "proj",
            [
                {"name": "task/a", "entityType": "task", "observations": ["x"]},
                {"name": "project/proj", "entityType": "project", "observations": ["y"]},
            ],
        )
        result = tools.create_relations(
            "proj",
            [{"source": "task/a", "target": "project/proj", "type": "belongs-to"}],
        )
        assert "error" in result

    def test_create_relations_error_names_expected_and_received_keys(self, server_db: Storage) -> None:
        result = tools.create_relations("proj", [{"from": "task/a", "to": "feature/b", "relationType": "implements"}])
        assert "source, target, type" in result["error"]
        assert "from, relationType, to" in result["error"]

    def test_create_entities_returns_error_for_strict_project_scoped_user_preferences(
        self, settings: Callable[..., None], monkeypatch: pytest.MonkeyPatch, server_db: Storage
    ) -> None:
        settings(strict_policy=True)
        result = tools.create_entities(
            "proj",
            [
                {
                    "name": "user-preferences/local",
                    "entityType": "user-preferences",
                    "observations": ["x"],
                    "relations": [{"target": "project/proj", "type": "belongs-to"}],
                }
            ],
        )
        assert "error" in result


class TestListProjects:
    def test_returns_all_projects(self, store: Storage) -> None:
        store.entities.create("alpha", [{"name": "e1", "entityType": "project", "observations": ["a"]}])
        store.entities.create("beta", [{"name": "e2", "entityType": "project", "observations": ["b"]}])
        assert store.projects.names() == ["alpha", "beta"]

    def test_empty_database(self, store: Storage) -> None:
        assert store.projects.names() == []


class TestSetEntityStatusTool:
    def test_bloat_warning_when_resolved_over_ceiling(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["a", "b", "c", "d"]}])
        result = tools.set_entity_status("proj", "e1", "resolved")
        assert "bloatWarning" in result

    def test_no_bloat_warning_at_or_below_ceiling(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["a", "b", "c"]}])
        result = tools.set_entity_status("proj", "e1", "resolved")
        assert "bloatWarning" not in result

    def test_no_bloat_warning_for_non_resolved_status(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["a", "b", "c", "d"]}])
        result = tools.set_entity_status("proj", "e1", "in-progress")
        assert "bloatWarning" not in result

    def test_missing_entity_returns_error(self, server_db: Storage) -> None:
        assert "error" in tools.set_entity_status("proj", "nope", "resolved")


class TestEntityLinksTool:
    ISSUE = "https://github.com/acme/widgets/issues/7"
    PR = "https://github.com/acme/widgets/pull/8"

    @pytest.fixture(autouse=True)
    def _seed(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "task/a", "entityType": "task", "observations": ["needle"]}])

    def test_full_read_lists_links_and_search_shows_a_count(self) -> None:
        assert "link_count" not in tools.search_nodes("proj", "needle")["entities"][0]
        assert tools.set_entity_links("proj", "task/a", add=[self.ISSUE, self.PR]) == {
            "name": "task/a",
            "links": [self.ISSUE, self.PR],
        }
        assert tools.get_entity_with_relations("proj", "task/a")["entity"]["links"] == [self.ISSUE, self.PR]
        entity = tools.search_nodes("proj", "needle")["entities"][0]
        assert entity["link_count"] == 2
        assert "links" not in entity

    def test_remove_and_duplicate_add(self) -> None:
        tools.set_entity_links("proj", "task/a", add=[self.ISSUE, self.PR])
        result = tools.set_entity_links("proj", "task/a", add=[self.PR], remove=[self.ISSUE])
        assert result["links"] == [self.PR]

    def test_non_url_is_rejected(self) -> None:
        assert "error" in tools.set_entity_links("proj", "task/a", add=["see issue 7"])
        assert "links" not in tools.get_entity_with_relations("proj", "task/a")["entity"]

    def test_merge_keeps_the_source_links(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "task/b", "entityType": "task", "observations": ["x"]}])
        tools.set_entity_links("proj", "task/a", add=[self.ISSUE, self.PR])
        tools.set_entity_links("proj", "task/b", add=[self.PR])
        tools.merge_entities("proj", "task/a", "task/b")
        assert tools.get_entity_with_relations("proj", "task/b")["entity"]["links"] == [self.PR, self.ISSUE]


class TestVoteEntityTool:
    def test_valid_vote_returns_new_score(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["x"]}])
        tools.vote("proj", "e1", 1)
        assert tools.vote("proj", "e1", 1) == {
            "name": "e1",
            "project": "proj",
            "vote_score": 2,
        }

    def test_invalid_vote_returns_error(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["x"]}])
        assert "error" in tools.vote("proj", "e1", 5)

    def test_missing_entity_returns_error(self, server_db: Storage) -> None:
        assert "error" in tools.vote("proj", "nope", 1)


class TestVoteObservationTool:
    def test_valid_vote_by_content_returns_new_score(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["x"]}])
        tools.vote("proj", "e1", 1, observation="x")
        assert tools.vote("proj", "e1", 1, observation="x") == {
            "entityName": "e1",
            "project": "proj",
            "observation": "x",
            "observationHash": None,
            "vote_score": 2,
        }

    def test_valid_vote_by_hash(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["x"]}])
        content_hash = server_db.reads.get_entity("proj", "e1").observations[0].content_hash
        result = tools.vote("proj", "e1", 1, observationHash=content_hash)
        assert result["vote_score"] == 1
        assert result["observationHash"] == content_hash

    def test_neither_addressing_votes_entity(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["x"]}])
        assert tools.vote("proj", "e1", 1) == {
            "name": "e1",
            "project": "proj",
            "vote_score": 1,
        }

    def test_both_addressing_returns_error(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["x"]}])
        content_hash = server_db.reads.get_entity("proj", "e1").observations[0].content_hash
        assert "error" in tools.vote("proj", "e1", 1, observation="x", observationHash=content_hash)

    def test_invalid_vote_returns_error(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["x"]}])
        assert "error" in tools.vote("proj", "e1", 5, observation="x")

    def test_missing_observation_returns_error(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["x"]}])
        assert "error" in tools.vote("proj", "e1", 1, observation="nope")


class TestAddObservationsTool:
    def test_returns_hashes_of_new_observations(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["a"]}])
        result = tools.add_observations("proj", "e1", ["b", "c"])
        assert result["count"] == 2
        assert result["hashes"] == [hash_observation("b"), hash_observation("c")]

    def test_provenance_is_stored_and_returned_in_reads(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["a"]}])
        tools.add_observations("proj", "e1", ["b"], provenance="user")
        tools.edit_observation("proj", "e1", hash_observation("b"), "b2", provenance="observed")
        tools.edit_observation("proj", "e1", hash_observation("b2"), "b3")
        observations = tools.get_entity_with_relations("proj", "e1")["entity"]["observations"]
        assert {o["content"]: o.get("from") for o in observations} == {"a": None, "b3": "observed"}
        assert "error" in tools.add_observations("proj", "e1", ["c"], provenance="guess")

    def test_triggers_are_stored_replaced_and_validated(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["a"]}])
        tools.add_observations("proj", "e1", ["b"], triggers=[{"kind": "pattern", "value": "push"}])
        tools.edit_observation("proj", "e1", hash_observation("b"), "b", triggers=[{"kind": "path", "value": "*.md"}])
        assert [(row["kind"], row["value"]) for row in server_db.observations.trigger_rows()] == [("path", "*.md")]
        assert "error" in tools.add_observations("proj", "e1", ["c"], triggers=[{"kind": "pattern", "value": "["}])

    def test_a_duplicate_or_merge_keeps_the_higher_ranked_provenance(self, server_db: Storage) -> None:
        entity = {"name": "e1", "entityType": "task", "observations": ["a", "b"], "provenance": "inferred"}
        server_db.entities.create("proj", [entity])
        tools.add_observations("proj", "e1", ["a"], provenance="user")
        tools.add_observations("proj", "e1", ["a", "c"], provenance="observed")
        tools.merge_observations("proj", "e1", hash_observation("c"), hash_observation("b"))
        server_db.entities.create("proj", [{"name": "e2", "entityType": "task", "observations": ["a", "b"]}])
        tools.merge_entities("proj", "e1", "e2")
        observations = tools.get_entity_with_relations("proj", "e2")["entity"]["observations"]
        assert {o["content"]: o.get("from") for o in observations} == {"a": "user", "b": "observed"}

    def test_a_missing_entity_suggests_the_closest_names(self, server_db: Storage) -> None:
        names = ["user-preferences/a-ci", "user-preferences/a-git", "user-preferences/a-tests", "pattern/other"]
        server_db.entities.create(
            "proj", [{"name": n, "entityType": n.split("/")[0], "observations": ["x"]} for n in names]
        )
        server_db.entities.create(
            "other", [{"name": "user-preferences/b-elsewhere", "entityType": "user-preferences", "observations": ["x"]}]
        )
        error = tools.add_observations("proj", "user-preferences", ["b"])["error"]
        assert error == (
            "Entity 'user-preferences' not found in project 'proj'. "
            "Did you mean: 'user-preferences/a-ci', 'user-preferences/a-git', 'user-preferences/a-tests'?"
        )
        assert "Did you mean: 'pattern/other'?" in tools.set_entity_status("proj", "pattern/othr", "resolved")["error"]
        assert "Did you mean: 'pattern/other'?" in tools.get_entity_with_relations("proj", "pattern/othr")["error"]
        tools.delete_entity("proj", "pattern/other")
        assert "Did you mean: 'pattern/other'?" in tools.restore_entity("proj", "pattern/othr")["error"]
        assert tools.add_observations("proj", "zzz", ["b"])["error"] == "Entity 'zzz' not found in project 'proj'"

    def test_a_duplicate_write_compares_each_row_by_id(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["a"]}])
        server_db.connection.write(
            "INSERT INTO observations (entity_id, content, content_hash, provenance) "
            "SELECT entity_id, content, content_hash, 'user' FROM observations"
        )
        tools.add_observations("proj", "e1", ["a"], provenance="observed")
        provenances = sorted(o.provenance for o in server_db.reads.get_entity("proj", "e1").observations)
        assert provenances == ["observed", "user"]

    def test_merges_rank_each_duplicate_row(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["a", "b"]}])
        server_db.connection.write(
            "INSERT INTO observations (entity_id, content, content_hash, provenance) "
            "SELECT entity_id, content, content_hash, 'user' FROM observations WHERE content = 'a'"
        )
        server_db.connection.write(
            "UPDATE observations SET provenance = 'inferred' WHERE content = 'b' "
            "AND entity_id = (SELECT id FROM entities WHERE name = 'e1')"
        )
        tools.merge_observations("proj", "e1", hash_observation("b"), hash_observation("a"))
        e1 = server_db.reads.get_entity("proj", "e1").observations
        assert sorted((o.provenance for o in e1), key=str) == ["inferred", "user"]
        user_entity = {"name": "e3", "entityType": "task", "observations": ["c"], "provenance": "user"}
        server_db.entities.create("proj", [user_entity])
        server_db.connection.write(
            "INSERT INTO observations (entity_id, content, content_hash) SELECT entity_id, content, content_hash "
            "FROM observations WHERE content = 'c'"
        )
        server_db.entities.create("proj", [{"name": "e4", "entityType": "task", "observations": ["c"]}])
        tools.merge_entities("proj", "e3", "e4")
        assert [o.provenance for o in server_db.reads.get_entity("proj", "e4").observations] == ["user"]

    def test_create_entities_schema_lists_provenance(self) -> None:
        tool = next(t for t in asyncio.run(server.mcp.list_tools()) if t.name == "create_entities")
        entity_schema = tool.input_schema["properties"]["entities"]["items"]["properties"]
        assert entity_schema["provenance"]["enum"] == ["user", "observed", "inferred"]


class TestDreamUserObservationGuards:
    def test_a_dream_cannot_remove_demote_or_forge_a_user_observation(self, server_db: Storage) -> None:
        dream_ctx = SimpleNamespace(headers={dream.DREAM_CALLER_HEADER: "1"})
        server_db.entities.create(
            "proj", [{"name": n, "entityType": "task", "observations": ["plain", "dup"]} for n in ("e1", "e2")]
        )
        server_db.observations.add("proj", "e1", ["ask"], provenance="user")
        ask, dup = hash_observation("ask"), hash_observation("dup")
        assert "error" in tools.delete_observations("proj", "e1", observationHashes=[ask], ctx=dream_ctx)
        assert "error" in tools.vote("proj", "e1", -1, observationHash=ask, ctx=dream_ctx)
        assert "error" in tools.merge_observations("proj", "e1", ask, dup, ctx=dream_ctx)
        assert "error" in tools.delete_entity("proj", "e1", ctx=dream_ctx)
        assert "error" in tools.merge_entities("proj", "e1", "e2", ctx=dream_ctx)
        assert tools.trim_observations_to_outcome("proj", "e1", [dup], ctx=dream_ctx)["deleted"] == 1
        assert "error" in tools.add_observations("proj", "e1", ["forged"], provenance="user", ctx=dream_ctx)
        provenances = {o.content: o.provenance for o in server_db.reads.get_entity("proj", "e1").observations}
        assert provenances == {"dup": None, "ask": "user"}
        assert tools.delete_observations("proj", "e1", ["ask"])["count"] == 1

    def test_a_dream_split_takes_provenance_from_the_source_row(
        self, server_db: Storage, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(server, "_observe_call", lambda *_: None)
        dream_ctx = SimpleNamespace(headers={dream.DREAM_CALLER_HEADER: "1"})
        server_db.entities.create("proj", [{"name": "knowledge/s", "entityType": "knowledge", "observations": ["x"]}])
        server_db.observations.add("proj", "knowledge/s", ["seen"], provenance="observed")
        server_db.observations.add("proj", "knowledge/s", ["guess"], provenance="inferred")
        relations = [{"target": "project/proj", "type": "part-of"}]
        entity = {"name": "knowledge/k", "entityType": "knowledge", "observations": ["seen"], "relations": relations}
        assert "error" in tools.create_entities("proj", [{**entity, "provenance": "observed"}], ctx=dream_ctx)
        tools.create_entities("proj", [entity], ctx=dream_ctx)
        assert "error" in tools.add_observations("proj", "knowledge/k", ["new"], provenance="observed", ctx=dream_ctx)
        tools.add_observations("proj", "knowledge/k", ["guess", "new"], ctx=dream_ctx)
        provenances = {o.content: o.provenance for o in server_db.reads.get_entity("proj", "knowledge/k").observations}
        assert provenances == {"seen": "observed", "guess": "inferred", "new": None}
        assert not server_db.connection.raw.in_transaction

    def test_a_dream_cannot_rename_or_root_over_a_tombstone_holding_a_user_observation(
        self, server_db: Storage
    ) -> None:
        dream_ctx = SimpleNamespace(headers={dream.DREAM_CALLER_HEADER: "1"})
        for project, name in (("proj", "knowledge/e1"), ("p2", "project/p2")):
            entity_type = name.split("/")[0]
            server_db.entities.create(project, [{"name": name, "entityType": entity_type, "observations": ["a"]}])
            server_db.observations.add(project, name, ["said"], provenance="user")
            assert "error" not in tools.delete_entity(project, name)
        server_db.entities.create("proj", [{"name": "knowledge/old", "entityType": "knowledge", "observations": ["o"]}])
        assert "Refused" in tools.rename_entity("proj", "knowledge/old", "knowledge/e1", ctx=dream_ctx)["error"]
        relations = [{"target": "project/p2", "type": "part-of"}]
        entity = {"name": "knowledge/k", "entityType": "knowledge", "observations": ["n"], "relations": relations}
        assert "Refused" in tools.create_entities("p2", [entity], ctx=dream_ctx)["error"]

    def test_a_dream_cannot_recreate_over_a_tombstone_holding_a_user_observation(self, server_db: Storage) -> None:
        dream_ctx = SimpleNamespace(headers={dream.DREAM_CALLER_HEADER: "1"})
        server_db.entities.create("proj", [{"name": "knowledge/e1", "entityType": "knowledge", "observations": ["a"]}])
        server_db.connection.write("UPDATE observations SET provenance = 'user'")
        assert "error" not in tools.delete_entity("proj", "knowledge/e1")
        relations = [{"target": "project/proj", "type": "part-of"}]
        entity = {"name": "knowledge/e1", "entityType": "knowledge", "observations": ["new"], "relations": relations}
        assert "Refused" in tools.create_entities("proj", [entity], ctx=dream_ctx)["error"]
        assert "error" not in tools.restore_entity("proj", "knowledge/e1")


class TestStatusObservationsRejected:
    _REJECTED: ClassVar[list[str]] = ["status: in-progress", "  Status: resolved", "STATUS:x"]

    @pytest.fixture
    def entity(self, server_db: Storage) -> Storage:
        server_db.entities.create("proj", [{"name": "task/e1", "entityType": "task", "observations": ["seed"]}])
        return server_db

    @staticmethod
    def _observations(db: Storage, name: str = "task/e1") -> list[str]:
        return obs_contents(db.reads.get_entity("proj", name))

    @pytest.mark.parametrize("text", _REJECTED)
    def test_add_observations_rejects_and_writes_nothing(self, entity: Storage, text: str) -> None:
        result = tools.add_observations("proj", "task/e1", ["fine", text])
        assert "set_entity_status" in result["error"]
        assert self._observations(entity) == ["seed"]

    @pytest.mark.parametrize("text", _REJECTED)
    def test_create_entities_rejects_and_writes_nothing(self, server_db: Storage, text: str) -> None:
        entities = [
            {"name": "feature/proj/a", "entityType": "feature", "observations": ["fine"], "relations": []},
            {"name": "task/b", "entityType": "task", "observations": ["fine", text]},
        ]
        result = tools.create_entities("proj", entities)
        assert "set_entity_status" in result["error"]
        assert server_db.reads.search("proj", "fine")["entities"] == []

    def test_a_status_observation_behind_a_provenance_label_is_rejected(self, entity: Storage) -> None:
        text = "User: status: resolved"
        assert "set_entity_status" in tools.add_observations("proj", "task/e1", [text], provenance="user")["error"]
        entity_data = {"name": "task/e3", "entityType": "task", "observations": [text], "provenance": "user"}
        assert "set_entity_status" in tools.create_entities("proj", [entity_data])["error"]
        assert self._observations(entity) == ["seed"]

    def test_a_status_observation_behind_a_date_label_is_rejected(self, entity: Storage) -> None:
        text = "2026-09-08: status: resolved"
        assert "set_entity_status" in tools.add_observations("proj", "task/e1", [text])["error"]
        created = tools.create_entities("proj", [{"name": "task/e3", "entityType": "task", "observations": [text]}])
        assert "set_entity_status" in created["error"]
        assert self._observations(entity) == ["seed"]

    @pytest.mark.parametrize("text", _REJECTED)
    def test_edit_observation_rejects_and_keeps_the_text(self, entity: Storage, text: str) -> None:
        result = tools.edit_observation("proj", "task/e1", hash_observation("seed"), text)
        assert "set_entity_status" in result["error"]
        assert self._observations(entity) == ["seed"]

    def test_edit_observation_rejects_a_partial_edit_that_makes_the_result_start_with_status(
        self, server_db: Storage
    ) -> None:
        server_db.entities.create("proj", [{"name": "task/e2", "entityType": "task", "observations": ["State: done"]}])
        result = tools.edit_observation("proj", "task/e2", hash_observation("State: done"), "Status", oldText="State")
        assert "set_entity_status" in result["error"]
        assert self._observations(server_db, "task/e2") == ["State: done"]

    def test_edit_observation_accepts_a_partial_edit_whose_fragment_starts_with_status(
        self, server_db: Storage
    ) -> None:
        server_db.entities.create("proj", [{"name": "task/e2", "entityType": "task", "observations": ["Note: old"]}])
        result = tools.edit_observation("proj", "task/e2", hash_observation("Note: old"), "status: new", oldText="old")
        assert "error" not in result

    @pytest.mark.parametrize("text", ["statuses are listed in the report", "Status code 404 handling"])
    def test_other_text_is_accepted_on_every_path(self, entity: Storage, text: str) -> None:
        assert "error" not in tools.add_observations("proj", "task/e1", [text])
        assert "error" not in tools.edit_observation("proj", "task/e1", hash_observation(text), text + " v2")
        created = {
            "name": "feature/proj/ok",
            "entityType": "feature",
            "observations": [text],
            "relations": [{"target": "project/proj", "type": "part-of"}],
        }
        assert "error" not in tools.create_entities("proj", [created])


class TestAddObservationsDescription:
    def test_description_asks_for_what_code_and_git_cannot_show(self) -> None:
        tool = next(t for t in asyncio.run(server.mcp.list_tools()) if t.name == "add_observations")
        assert "MUST store only what code and git can't show" in (tool.description or "")
        assert "implementation narration" in (tool.description or "")
        assert "external outcome" in (tool.description or "")


class TestDeleteObservationsTool:
    def test_delete_by_content(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["a", "b"]}])
        result = tools.delete_observations("proj", "e1", observations=["a"])
        assert result["count"] == 1
        assert result["hashes"] == [hash_observation("a")]
        assert obs_contents(server_db.reads.get_entity("proj", "e1")) == ["b"]

    def test_delete_by_hash(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["a", "b"]}])
        result = tools.delete_observations("proj", "e1", observationHashes=[hash_observation("a")])
        assert result["count"] == 1
        assert obs_contents(server_db.reads.get_entity("proj", "e1")) == ["b"]


class TestRestoreObservationsTool:
    def test_restores_deleted_observations_by_hash_and_content(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["a", "b"]}])
        deleted = tools.delete_observations("proj", "e1", observations=["a", "b"])["hashes"]
        by_hash = tools.restore_observations("proj", "e1", observationHashes=[deleted[0]])
        assert by_hash["count"] == 1
        assert by_hash["hashes"] == [deleted[0]]
        by_content = tools.restore_observations("proj", "e1", observations=["b"])
        assert by_content["hashes"] == [deleted[1]]
        assert obs_contents(server_db.reads.get_entity("proj", "e1")) == ["a", "b"]

    def test_missing_entity_returns_error(self, server_db: Storage) -> None:
        assert "error" in tools.restore_observations("proj", "nope", observationHashes=["x"])

    def test_empty_request_error_names_tool_parameter(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["a"]}])
        assert "observationHashes" in tools.restore_observations("proj", "e1")["error"]


class TestRestoreRelationTool:
    def test_restore_makes_deleted_relation_visible(self, server_db: Storage) -> None:
        server_db.entities.create(
            "proj",
            [
                {"name": "a", "entityType": "feature", "observations": ["x"]},
                {"name": "b", "entityType": "project", "observations": ["y"]},
            ],
        )
        server_db.relations.create("proj", [Relation(source="a", target="b", relation_type="belongs-to")])
        tools.delete_relation("proj", "a", "b", "belongs-to")
        result = tools.restore_relation("proj", "a", "b", "belongs-to")
        assert result == {"message": "Restored relation 'a' -> 'b' (belongs-to) in project 'proj'."}
        assert len(server_db.reads.get_entity_with_relations("proj", "a")["relations"]) == 1

    def test_unknown_relation_returns_error(self, server_db: Storage) -> None:
        assert "error" in tools.restore_relation("proj", "a", "b", "belongs-to")


class TestTrimObservationsToOutcomeTool:
    def test_trim_returns_deleted_count(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["a", "b", "c"]}])
        result = tools.trim_observations_to_outcome("proj", "e1", [hash_observation("a")])
        assert result["message"] == "Trimmed 2 observation(s) from 'e1'."
        assert result["deleted"] == 2
        assert sorted(result["hashes"]) == sorted([hash_observation("b"), hash_observation("c")])
        assert obs_contents(server_db.reads.get_entity("proj", "e1")) == ["a"]

    def test_dream_trim_keeps_user_corrections(self, server_db: Storage) -> None:
        server_db.entities.create(
            "proj", [{"name": "e1", "entityType": "task", "observations": ["a", "User pushed back on b", "c"]}]
        )
        dream_ctx = SimpleNamespace(headers={dream.DREAM_CALLER_HEADER: "1"})
        result = tools.trim_observations_to_outcome("proj", "e1", [hash_observation("a")], ctx=dream_ctx)
        assert result["hashes"] == [hash_observation("c")]
        assert obs_contents(server_db.reads.get_entity("proj", "e1")) == ["a", "User pushed back on b"]

    def test_non_dream_trim_may_drop_corrections(self, server_db: Storage) -> None:
        server_db.entities.create(
            "proj", [{"name": "e1", "entityType": "task", "observations": ["a", "User pushed back on b"]}]
        )
        tools.trim_observations_to_outcome("proj", "e1", [hash_observation("a")])
        assert obs_contents(server_db.reads.get_entity("proj", "e1")) == ["a"]

    def test_context_is_not_part_of_the_trim_schema(self) -> None:
        tool = next(t for t in asyncio.run(server.mcp.list_tools()) if t.name == "trim_observations_to_outcome")
        assert set(tool.input_schema["properties"]) == {"project", "name", "keep_hashes"}

    def test_empty_keep_hashes_returns_error(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["a"]}])
        assert "error" in tools.trim_observations_to_outcome("proj", "e1", [])

    def test_missing_entity_returns_error(self, server_db: Storage) -> None:
        assert "error" in tools.trim_observations_to_outcome("proj", "nope", ["deadbeef"])


class TestBulkRenameEntityTool:
    def test_rename_returns_message(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "a", "entityType": "task", "observations": ["x"]}])
        result = tools.rename_entity("proj", "a", "a2")
        assert "message" in result
        assert server_db.entities.exists_in("a2", "proj")

    def test_collision_returns_error(self, server_db: Storage) -> None:
        server_db.entities.create(
            "proj",
            [
                {"name": "a", "entityType": "task", "observations": ["x"]},
                {"name": "b", "entityType": "task", "observations": ["y"]},
            ],
        )
        assert "error" in tools.rename_entity("proj", "a", "b")

    def test_missing_entity_returns_error(self, server_db: Storage) -> None:
        assert "error" in tools.rename_entity("proj", "missing", "new")


class TestRenameEntityTypeChange:
    @staticmethod
    def _current(mock_db: MagicMock, entity_type: str, relations: list[str]) -> None:
        mock_db.reads.get_entity_with_relations.return_value = {
            "entity": SimpleNamespace(entity_type=entity_type),
            "relations": relations,
        }

    def test_type_prefix_change_passes_new_type(self, mock_db: MagicMock) -> None:
        self._current(mock_db, "project", ["rel"])
        result = tools.rename_entity("proj", "project/x", "task/x")
        mock_db.entities.rename.assert_called_once_with("proj", "project/x", "task/x", entity_type="task")
        assert result == {
            "message": "Renamed 'project/x' to 'task/x' in project 'proj'. "
            "Entity type changed from 'project' to 'task'."
        }

    def test_type_change_without_relation_errors(self, mock_db: MagicMock) -> None:
        self._current(mock_db, "project", [])
        result = tools.rename_entity("proj", "project/x", "task/x")
        assert result == {"error": "Changing to 'task' needs at least one relation - create_relations first."}
        mock_db.entities.rename.assert_not_called()

    def test_change_to_relation_exempt_type_needs_no_relation(self, mock_db: MagicMock) -> None:
        self._current(mock_db, "task", [])
        tools.rename_entity("proj", "task/x", "project/proj")
        mock_db.entities.rename.assert_called_once_with("proj", "task/x", "project/proj", entity_type="project")

    def test_rename_to_other_project_root_errors(self, mock_db: MagicMock) -> None:
        self._current(mock_db, "task", ["rel"])
        result = tools.rename_entity("proj", "task/x", "project/other")
        assert "must be named 'project/proj'" in str(result["error"])
        mock_db.entities.rename.assert_not_called()

    def test_same_type_prefix_keeps_type_unchanged_message(self, mock_db: MagicMock) -> None:
        self._current(mock_db, "task", [])
        result = tools.rename_entity("proj", "task/x", "task/y")
        mock_db.entities.rename.assert_called_once_with("proj", "task/x", "task/y", entity_type="task")
        assert result == {"message": "Renamed 'task/x' to 'task/y' in project 'proj'."}

    def test_unprefixed_name_leaves_type_alone(self, mock_db: MagicMock) -> None:
        self._current(mock_db, "task", [])
        result = tools.rename_entity("proj", "a", "a2")
        mock_db.entities.rename.assert_called_once_with("proj", "a", "a2", entity_type=None)
        assert result == {"message": "Renamed 'a' to 'a2' in project 'proj'."}


class TestMoveEntityCrossScopeTool:
    def test_move_keeps_relations(self, server_db: Storage) -> None:
        server_db.entities.create(
            "src",
            [
                {"name": "a", "entityType": "feature", "observations": ["x"]},
                {"name": "b", "entityType": "project", "observations": ["y"]},
            ],
        )
        server_db.relations.create("src", [Relation(source="a", target="b", relation_type="belongs-to")])
        result = tools.move_entity_cross_scope("src", "dst", "a")
        assert result == {"message": "Moved 'a' from 'src' to 'dst'."}
        assert tools.get_entity_with_relations("dst", "a")["relations"] == ["a belongs-to src:b"]


class TestCrossScopeRelationTools:
    def test_search_all_projects_lists_an_edge_to_a_hit_in_another_scope(self, server_db: Storage) -> None:
        server_db.entities.create("p1", [{"name": "a", "entityType": "project", "observations": ["x"]}])
        server_db.entities.create("p2", [{"name": "b", "entityType": "project", "observations": ["kafka"]}])
        server_db.relations.create("p1", [Relation("a", "b", "depends-on", target_project="p2")])
        result = tools.search_all_projects("kafka")
        assert result["results"]["p2"]["relations"] == ["p1:a depends-on b"]

    def test_create_relation_across_scopes(self, server_db: Storage) -> None:
        server_db.entities.create("p1", [{"name": "a", "entityType": "project", "observations": ["x"]}])
        server_db.entities.create("p2", [{"name": "b", "entityType": "project", "observations": ["y"]}])
        result = tools.create_relations(
            "p1", [{"source": "a", "target": "b", "type": "depends-on", "target_project": "p2"}]
        )
        assert "error" not in result
        assert tools.get_entity_with_relations("p2", "b")["relations"] == ["p1:a depends-on b"]

    def test_target_collision_returns_error(self, server_db: Storage) -> None:
        server_db.entities.create("src", [{"name": "e1", "entityType": "task", "observations": ["x"]}])
        server_db.entities.create("dst", [{"name": "e1", "entityType": "task", "observations": ["y"]}])
        assert "error" in tools.move_entity_cross_scope("src", "dst", "e1")

    def test_missing_entity_returns_error(self, server_db: Storage) -> None:
        assert "error" in tools.move_entity_cross_scope("src", "dst", "missing")


class TestSearchNodesObservationShape:
    def test_search_output_carries_content_hash_per_observation(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "task/a", "entityType": "task", "observations": ["needle"]}])
        entity = tools.search_nodes("proj", "needle")["entities"][0]
        observation = entity["observations"][0]
        assert observation["content"] == "needle"
        assert observation["content_hash"] == hash_observation("needle")
        assert "vote_score" not in observation


class TestEntityWireShape:
    def _seed(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "task/a", "entityType": "task", "observations": ["needle"]}])

    def test_compact_entity_has_no_observations_key(self, server_db: Storage) -> None:
        self._seed(server_db)
        entity = tools.search_nodes("proj", "needle", compact=True)["entities"][0]
        assert "observations" not in entity

    def test_read_output_has_no_entity_type(self, server_db: Storage) -> None:
        self._seed(server_db)
        assert "entity_type" not in tools.search_nodes("proj", "needle")["entities"][0]
        assert "entity_type" not in tools.read_graph("proj")["entities"][0]
        assert "entity_type" not in tools.get_entity_with_relations("proj", "task/a")["entity"]

    def test_dates_have_no_time_of_day(self, server_db: Storage) -> None:
        self._seed(server_db)
        server_db.connection.write("UPDATE entities SET updated_at = datetime('now', '+2 days')")
        entity = tools.search_nodes("proj", "needle")["entities"][0]
        assert len(entity["created_at"]) == len("YYYY-MM-DD")
        assert len(entity["updated_at"]) == len("YYYY-MM-DD")

    def test_updated_at_omitted_on_the_creation_date(self, server_db: Storage) -> None:
        self._seed(server_db)
        entity = tools.search_nodes("proj", "needle")["entities"][0]
        assert "created_at" in entity
        assert "updated_at" not in entity

    def test_grouped_entities_have_no_project_name(self, server_db: Storage) -> None:
        self._seed(server_db)
        entity = tools.search_all_projects("needle")["results"]["proj"]["entities"][0]
        assert "project_name" not in entity


class TestDedupedReads:
    @pytest.fixture(autouse=True)
    def _seed(self, server_db: Storage, request: pytest.FixtureRequest) -> None:
        self.window = request.node.name
        seeds = {"a": "alpha needle", "b": "beta"}
        entities = [{"name": k, "entityType": "x", "observations": [v]} for k, v in seeds.items()]
        server_db.entities.create("proj", entities)
        server_db.relations.create("proj", [Relation(source="a", target="b", relation_type="belongs-to")])

    def _search(self, turn: int, window: str | None = None, **kw: object) -> dict[str, Any]:
        return tools.search_nodes("proj", "needle", context_window_id=window or self.window, context_turn=turn, **kw)

    def test_repeat_in_same_window_returns_hashes(self) -> None:
        self._search(1)
        second = self._search(2)
        assert second["entities"][0] == {**second["entities"][0], "seen": [hash_observation("alpha needle")]}
        assert "observations" not in second["entities"][0]
        assert "include_seen" in second["seen_note"]

    def test_a_provenance_change_is_sent_again_in_full(self) -> None:
        self._search(1)
        tools.add_observations("proj", "a", ["alpha needle"], provenance="user")
        assert obs_contents(self._search(2)["entities"][0]) == ["alpha needle"]

    def test_a_provenance_change_back_is_sent_again_in_full(self) -> None:
        self._search(1)
        tools.add_observations("proj", "a", ["alpha needle"], provenance="observed")
        self._search(2)
        server._get_db().connection.write("UPDATE observations SET provenance = NULL")
        assert obs_contents(self._search(3)["entities"][0]) == ["alpha needle"]

    def test_full_text_for_include_seen_ttl_other_or_missing_window(
        self, settings: Callable[..., None], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        settings(dedupe_turns=5)
        self._search(1)
        bare = tools.search_nodes("proj", "needle")
        full = [self._search(2, include_seen=True), self._search(7), self._search(2, "other"), bare]
        assert [obs_contents(result["entities"][0]) for result in full] == [["alpha needle"]] * 4

    def test_related_and_grouped_entities_dedupe_but_target_stays_full(self) -> None:
        window = {"context_window_id": self.window}
        tools.search_nodes("proj", "alpha beta", context_turn=1, **window)
        result = tools.get_entity_with_relations("proj", "a", context_turn=2, **window)
        assert obs_contents(result["entity"]) == ["alpha needle"]
        assert result["relatedEntities"][0]["seen"] == [hash_observation("beta")]
        grouped = tools.search_all_projects("beta", context_turn=3, **window)["results"]["proj"]["entities"][0]
        assert grouped["seen"] == [hash_observation("beta")]


class TestSearchAllProjectsNamesOnly:
    def _seed(self, server_db: Storage) -> None:
        server_db.entities.create(
            "p1",
            [
                {"name": "project/p1", "entityType": "project", "observations": ["needle"]},
                {
                    "name": "task/a",
                    "entityType": "task",
                    "observations": ["needle"],
                    "status": "planned",
                    "relations": [{"target": "project/p1", "type": "implements"}],
                },
            ],
        )
        server_db.entities.create(
            "p2", [{"name": "feature/b", "entityType": "feature", "observations": ["needle"], "status": "blocked"}]
        )

    def test_returns_name_and_status_strings_grouped_by_project(self, server_db: Storage) -> None:
        self._seed(server_db)
        result = tools.search_all_projects("needle", names_only=True)
        assert set(result) == {"results"}
        assert sorted(result["results"]["p1"]) == ["project/p1", "task/a planned"]
        assert result["results"]["p2"] == ["feature/b blocked"]

    def test_limit_is_honoured(self, server_db: Storage) -> None:
        self._seed(server_db)
        result = tools.search_all_projects("needle", names_only=True, limit=1)
        assert sum(len(names) for names in result["results"].values()) == 1

    def test_entity_type_and_status_filters_apply(self, server_db: Storage) -> None:
        self._seed(server_db)
        by_type = tools.search_all_projects("needle", names_only=True, entityType="feature")
        assert by_type["results"] == {"p2": ["feature/b blocked"]}
        by_status = tools.search_all_projects("needle", names_only=True, status="planned")
        assert by_status["results"] == {"p1": ["task/a planned"]}


class TestRestoreEntityTool:
    def test_restore_makes_soft_deleted_entity_visible(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["x"]}])
        soft_delete_store(server_db, "proj", "e1")
        result = tools.restore_entity("proj", "e1")
        assert result == {"message": "Restored entity 'e1' in project 'proj'."}
        assert obs_contents(server_db.reads.get_entity("proj", "e1")) == ["x"]

    def test_missing_entity_returns_error(self, server_db: Storage) -> None:
        assert "error" in tools.restore_entity("proj", "nope")


class TestMergeEntitiesTool:
    def test_merge_reports_counts_and_folds_source(self, server_db: Storage) -> None:
        server_db.entities.create(
            "proj",
            [
                {"name": "dup", "entityType": "task", "observations": ["from-source"]},
                {"name": "canon", "entityType": "task", "observations": ["from-target"]},
            ],
        )
        result = tools.merge_entities("proj", "dup", "canon")
        assert result["message"] == "Merged 'dup' into 'canon' in project 'proj'."
        assert result["observations_merged"] == 1
        assert "from-source" in obs_contents(server_db.reads.get_entity("proj", "canon"))
        with pytest.raises(ValueError, match="not found"):
            server_db.reads.get_entity("proj", "dup")

    def test_merge_into_self_returns_error(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["a"]}])
        assert "error" in tools.merge_entities("proj", "e1", "e1")

    def test_missing_entity_returns_error(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "canon", "entityType": "task", "observations": ["b"]}])
        assert "error" in tools.merge_entities("proj", "nope", "canon")


class TestMergeObservationsTool:
    def test_merge_reports_count_and_removes_source(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["source", "target"]}])
        entity = server_db.reads.get_entity("proj", "e1")
        hashes = {o.content: o.content_hash for o in entity.observations}
        result = tools.merge_observations("proj", "e1", hashes["source"], hashes["target"])
        assert result["message"] == "Merged observation into target in 'e1'."
        assert result["merged"] == 1
        assert result["hashes"] == [hashes["source"]]
        assert obs_contents(server_db.reads.get_entity("proj", "e1")) == ["target"]

    def test_unknown_hash_returns_error(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "e1", "entityType": "task", "observations": ["t"]}])
        target = server_db.reads.get_entity("proj", "e1").observations[0].content_hash
        assert "error" in tools.merge_observations("proj", "e1", "deadbeef", target)


class TestProjectPathTools:
    def test_set_project_paths_registers_and_creates_root(self, server_db: Storage, tmp_path: Path) -> None:
        repo = tmp_path / "repo"
        repo.mkdir()
        result = tools.set_metadata("platform", "paths", [str(repo)])
        assert result["paths"]
        assert server_db.reads.get_entity("platform", "project/platform").entity_type == "project"

    def test_set_project_paths_returns_only_own_paths(self, server_db: Storage, tmp_path: Path) -> None:
        repo_a = tmp_path / "a"
        repo_b = tmp_path / "b"
        repo_a.mkdir()
        repo_b.mkdir()
        tools.set_metadata("first", "paths", [str(repo_a)])
        result = tools.set_metadata("second", "paths", [str(repo_b)])
        assert result["paths"] == [normalize_path(str(repo_b))]

    def test_get_project_for_path_hit_and_miss(self, server_db: Storage, tmp_path: Path) -> None:
        repo = tmp_path / "repo"
        repo.mkdir()
        tools.set_metadata("platform", "paths", [str(repo)])
        assert tools.get_project_for_path(str(repo / "x.py")) == {"project": "platform"}
        assert tools.get_project_for_path(str(tmp_path / "other")) == {"project": None}

    def test_list_project_paths_returns_mappings(self, server_db: Storage, tmp_path: Path) -> None:
        repo = tmp_path / "repo"
        repo.mkdir()
        tools.set_metadata("platform", "paths", [str(repo)])
        mappings = tools.list_metadata("paths")["mappings"]
        assert mappings == [{"project": "platform", "path": normalize_path(str(repo))}]

    def test_duplicate_path_returns_error(self, server_db: Storage, tmp_path: Path) -> None:
        repo = tmp_path / "repo"
        repo.mkdir()
        tools.set_metadata("platform", "paths", [str(repo)])
        result = tools.set_metadata("other", "paths", [str(repo)])
        assert "error" in result

    def test_delete_project_removes_empty_scope(self, server_db: Storage, tmp_path: Path) -> None:
        repo = tmp_path / "repo"
        repo.mkdir()
        tools.set_metadata("doomed", "paths", [str(repo)])
        server_db.entities.delete("doomed", "project/doomed")
        assert tools.delete_project("doomed") == {"message": "Deleted project 'doomed'."}
        assert "doomed" not in server_db.projects.names()

    def test_delete_project_non_empty_returns_error(self, server_db: Storage) -> None:
        tools.set_metadata("busy", "paths", [])
        result = tools.delete_project("busy")
        assert "error" in result

    def test_move_project_entities(self, server_db: Storage) -> None:
        server_db.entities.create("src", [{"name": "e1", "entityType": "task", "observations": ["a"]}])
        server_db.entities.create("dst", [{"name": "d0", "entityType": "task", "observations": ["x"]}])
        assert tools.move_project_entities("src", "dst") == {
            "message": "Moved 1 entities from 'src' to 'dst'.",
            "moved": 1,
        }
        assert obs_contents(server_db.reads.get_entity("dst", "e1")) == ["a"]

    def test_move_project_entities_collision_returns_error(self, server_db: Storage) -> None:
        server_db.entities.create("src", [{"name": "dup", "entityType": "task", "observations": ["a"]}])
        server_db.entities.create("dst", [{"name": "dup", "entityType": "task", "observations": ["b"]}])
        assert "error" in tools.move_project_entities("src", "dst")

    def test_get_paths_for_project_hit_and_miss(self, server_db: Storage, tmp_path: Path) -> None:
        repo = tmp_path / "repo"
        repo.mkdir()
        tools.set_metadata("platform", "paths", [str(repo)])
        assert tools.list_metadata("paths", "platform") == {"paths": [normalize_path(str(repo))]}
        assert tools.list_metadata("paths", "ghost") == {"paths": []}


class TestProjectGroupTools:
    def test_set_project_groups_registers_and_creates_root(self, server_db: Storage) -> None:
        result = tools.set_metadata("platform", "groups", ["tooling"])
        assert result == {"project": "platform", "members": []}
        assert server_db.reads.get_entity("platform", "project/platform").entity_type == "project"

    def test_set_project_groups_returns_siblings(self, server_db: Storage) -> None:
        tools.set_metadata("first", "groups", ["tooling"])
        result = tools.set_metadata("second", "groups", ["tooling"])
        assert result == {"project": "second", "members": ["first"]}

    def test_list_project_groups_returns_mappings(self, server_db: Storage) -> None:
        tools.set_metadata("platform", "groups", ["tooling"])
        mappings = tools.list_metadata("groups")["mappings"]
        assert mappings == [{"project": "platform", "group": "tooling"}]

    def test_get_group_members_hit_and_miss(self, server_db: Storage) -> None:
        tools.set_metadata("first", "groups", ["tooling"])
        tools.set_metadata("second", "groups", ["tooling"])
        assert tools.get_group_members("first") == {"members": ["second"]}
        assert tools.get_group_members("solo") == {"members": []}

    def test_set_project_groups_empty_project_returns_error(self, server_db: Storage) -> None:
        assert "error" in tools.set_metadata("", "groups", ["tooling"])


class TestProjectRetentionTools:
    def test_set_and_list_retention(self, server_db: Storage) -> None:
        tools.set_metadata("first", "retention", ["purge_grace=7", "surfaced_retention=30"])
        result = tools.set_metadata("first", "retention", add=["purge_grace=3"], remove=["surfaced_retention"])
        assert result == {"project": "first", "retention": {"purge_grace": 3}}
        tools.set_metadata("second", "retention", ["orphan_gc=-1"])
        assert tools.list_metadata("retention")["mappings"] == [
            {"project": "first", "setting": "purge_grace", "days": 3},
            {"project": "second", "setting": "orphan_gc", "days": -1},
        ]
        assert tools.list_metadata("retention", "second") == {"retention": {"orphan_gc": -1}}

    @pytest.mark.parametrize("entry", ["unknown=3", "purge_grace", "purge_grace=soon"])
    def test_invalid_retention_entry_returns_error(self, server_db: Storage, entry: str) -> None:
        assert "error" in tools.set_metadata("first", "retention", [entry])

    def test_project_with_retention_can_be_deleted(self, server_db: Storage) -> None:
        server_db.projects.set_retention("first", ["purge_grace=7"])
        server_db.projects.delete("first")
        assert tools.list_metadata("retention")["mappings"] == []


@pytest.fixture
def mock_db() -> Iterator[MagicMock]:
    original = server._db
    db = MagicMock()
    server._db = db
    yield db
    server._db = original


class TestSetMetadataDelta:
    def test_add_and_remove_paths_forwarded(self, mock_db: MagicMock) -> None:
        mock_db.projects.paths_for.return_value = ["/a"]
        result = tools.set_metadata("platform", "paths", add=["/a"], remove=["/b"])
        mock_db.projects.update_paths.assert_called_once_with("platform", ["/a"], ["/b"])
        mock_db.projects.set_paths.assert_not_called()
        assert result == {"project": "platform", "paths": ["/a"]}

    def test_add_and_remove_groups_forwarded(self, mock_db: MagicMock) -> None:
        mock_db.projects.group_members.return_value = ["sibling"]
        result = tools.set_metadata("platform", "groups", add=["g"])
        mock_db.projects.update_groups.assert_called_once_with("platform", ["g"], [])
        mock_db.projects.set_groups.assert_not_called()
        assert result == {"project": "platform", "members": ["sibling"]}

    def test_values_still_replaces(self, mock_db: MagicMock) -> None:
        mock_db.projects.paths_for.return_value = ["/a"]
        tools.set_metadata("platform", "paths", ["/a"])
        mock_db.projects.set_paths.assert_called_once_with("platform", ["/a"])
        mock_db.projects.update_paths.assert_not_called()

    def test_empty_values_still_replaces(self, mock_db: MagicMock) -> None:
        mock_db.projects.group_members.return_value = []
        tools.set_metadata("platform", "groups", [])
        mock_db.projects.set_groups.assert_called_once_with("platform", [])

    def test_empty_add_and_remove_is_noop(self, mock_db: MagicMock) -> None:
        mock_db.projects.paths_for.return_value = ["/a"]
        result = tools.set_metadata("platform", "paths", add=[], remove=[])
        mock_db.projects.update_paths.assert_not_called()
        mock_db.projects.set_paths.assert_not_called()
        assert result == {"project": "platform", "paths": ["/a"]}

    @pytest.mark.parametrize("extra", [{"add": ["/a"]}, {"remove": ["/a"]}])
    def test_values_with_add_or_remove_errors(self, mock_db: MagicMock, extra: dict[str, list[str]]) -> None:
        result = tools.set_metadata("platform", "paths", ["/b"], **extra)
        assert result == {"error": "Pass values to replace, or add/remove to change entries - not both."}
        mock_db.projects.set_paths.assert_not_called()

    def test_no_arguments_errors(self, mock_db: MagicMock) -> None:
        assert tools.set_metadata("platform", "paths") == {"error": "Provide values, add, or remove."}

    def test_invalid_kind_with_add_errors(self, mock_db: MagicMock) -> None:
        assert "Invalid kind" in str(tools.set_metadata("platform", "bogus", add=["x"])["error"])


class TestEditObservationTool:
    def test_forwards_arguments_and_returns_new_hash(self, mock_db: MagicMock) -> None:
        mock_db.observations.edit.return_value = "newhash"
        result = tools.edit_observation("proj", "e1", "oldhash", "fixed", oldText="broken")
        mock_db.observations.edit.assert_called_once_with(
            "proj", "e1", "oldhash", "fixed", "broken", provenance=None, triggers=None
        )
        assert result == {"message": "Edited observation on 'e1'.", "hash": "newhash"}

    def test_old_text_defaults_to_whole_replace(self, mock_db: MagicMock) -> None:
        mock_db.observations.edit.return_value = "newhash"
        tools.edit_observation("proj", "e1", "oldhash", "fixed")
        mock_db.observations.edit.assert_called_once_with(
            "proj", "e1", "oldhash", "fixed", None, provenance=None, triggers=None
        )

    def test_value_error_returned_as_error(self, mock_db: MagicMock) -> None:
        mock_db.observations.edit.side_effect = ValueError("oldText not found in observation")
        assert tools.edit_observation("proj", "e1", "h", "x", oldText="y") == {
            "error": "oldText not found in observation"
        }


class TestMetadataToolInvalidKind:
    def test_list_metadata_invalid_kind_returns_error(self, server_db: Storage) -> None:
        assert "error" in tools.list_metadata("bogus")

    def test_set_metadata_invalid_kind_returns_error(self, server_db: Storage) -> None:
        assert "error" in tools.set_metadata("platform", "bogus", ["x"])


class TestSearchTools:
    def test_search_nodes_match_all_narrows_results(self, server_db: Storage) -> None:
        server_db.entities.create(
            "proj",
            [
                {"name": "a", "entityType": "task", "observations": ["alpha only"]},
                {"name": "both", "entityType": "task", "observations": ["alpha beta"]},
            ],
        )
        default = tools.search_nodes("proj", "alpha beta")
        strict = tools.search_nodes("proj", "alpha beta", match_all=True)
        assert {e["name"] for e in default["entities"]} == {"a", "both"}
        assert {e["name"] for e in strict["entities"]} == {"both"}

    def test_search_nodes_blends_dense_hits_when_semantic_enabled(
        self, server_db: Storage, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def embedder(texts: list[str]) -> list[list[float]]:
            return [
                [float("kafka" in text or "broker" in text) + 0.01, float("tomato" in text) + 0.01] for text in texts
            ]

        server_db.entities.create(
            "proj",
            [
                {"name": "lexical", "entityType": "note", "observations": ["retention window"]},
                {"name": "dense", "entityType": "note", "observations": ["broker"]},
            ],
        )
        semantic.embed_entities(server_db, embedder, semantic.DEFAULT_MODEL)
        monkeypatch.setattr(server, "_embedder", lambda: embedder)

        assert [e["name"] for e in tools.search_nodes("proj", "kafka retention")["entities"]] == ["lexical"]
        monkeypatch.setattr(server, "get_semantic_enabled", lambda: True)
        found = tools.search_nodes("proj", "kafka retention")["entities"]
        assert {e["name"] for e in found} == {"lexical", "dense"}

    def test_search_all_projects_match_all_narrows_results(self, server_db: Storage) -> None:
        server_db.entities.create("p1", [{"name": "a", "entityType": "task", "observations": ["alpha only"]}])
        server_db.entities.create("p2", [{"name": "both", "entityType": "task", "observations": ["alpha beta"]}])
        default = tools.search_all_projects("alpha beta")["results"]
        strict = tools.search_all_projects("alpha beta", match_all=True)["results"]
        assert set(default) == {"p1", "p2"}
        assert set(strict) == {"p2"}

    def test_search_nodes_status_list_ors_statuses(self, server_db: Storage) -> None:
        server_db.entities.create(
            "proj",
            [
                {"name": "a", "entityType": "task", "observations": ["x"], "status": "planned"},
                {
                    "name": "b",
                    "entityType": "task",
                    "observations": ["x"],
                    "status": "in-progress",
                },
                {"name": "c", "entityType": "task", "observations": ["x"], "status": "resolved"},
            ],
        )
        result = tools.search_nodes("proj", "x", status=["planned", "in-progress"])
        assert {e["name"] for e in result["entities"]} == {"a", "b"}

    def test_search_all_projects_projects_filter_narrows_to_named_projects(self, server_db: Storage) -> None:
        server_db.entities.create("p1", [{"name": "a", "entityType": "task", "observations": ["hello"]}])
        server_db.entities.create("p2", [{"name": "b", "entityType": "task", "observations": ["hello"]}])
        server_db.entities.create("p3", [{"name": "c", "entityType": "task", "observations": ["hello"]}])
        result = tools.search_all_projects("hello", projects=["p1", "p2"])["results"]
        assert set(result) == {"p1", "p2"}

    def test_search_all_projects_expand_groups_unions_siblings(self, server_db: Storage) -> None:
        tools.set_metadata("p1", "groups", ["ecosystem"])
        tools.set_metadata("p2", "groups", ["ecosystem"])
        server_db.entities.create("p1", [{"name": "a", "entityType": "task", "observations": ["hello"]}])
        server_db.entities.create("p2", [{"name": "b", "entityType": "task", "observations": ["hello"]}])
        server_db.entities.create("p3", [{"name": "c", "entityType": "task", "observations": ["hello"]}])
        result = tools.search_all_projects("hello", projects=["p1"], expand_groups=True)["results"]
        assert set(result) == {"p1", "p2"}

    def test_search_all_projects_expand_groups_without_projects_errors(self, server_db: Storage) -> None:
        assert "error" in tools.search_all_projects("hello", expand_groups=True)

    def test_search_all_projects_returns_each_relation_only_under_its_project(self, server_db: Storage) -> None:
        server_db.entities.create(
            "p1",
            [
                {"name": "feature/a", "entityType": "feature", "observations": ["hello"]},
                {"name": "project/p1", "entityType": "project", "observations": ["hello"]},
            ],
        )
        server_db.relations.create(
            "p1", [Relation(source="feature/a", target="project/p1", relation_type="belongs-to")]
        )
        result = tools.search_all_projects("hello")
        assert result["results"]["p1"]["relations"] == ["feature/a belongs-to project/p1"]
        assert "relations" not in result

    def test_search_all_projects_groups_relations_by_owning_project(self, server_db: Storage) -> None:
        for proj in ("aaa", "zzz"):
            server_db.entities.create(
                proj,
                [
                    {"name": "task/shared", "entityType": "task", "observations": ["hello"]},
                    {"name": f"project/{proj}", "entityType": "project", "observations": ["hello"]},
                ],
            )
            server_db.relations.create(
                proj,
                [
                    Relation(
                        source="task/shared",
                        target=f"project/{proj}",
                        relation_type="relates-to",
                    )
                ],
            )
        groups = tools.search_all_projects("hello")["results"]
        for proj in ("aaa", "zzz"):
            assert groups[proj]["relations"] == [f"task/shared relates-to project/{proj}"]

    def test_search_nodes_forwards_include_archived(self, server_db: Storage) -> None:
        server_db.entities.create(
            "proj",
            [
                {
                    "name": "a",
                    "entityType": "task",
                    "observations": ["keyword"],
                    "status": "archived",
                }
            ],
        )
        default = tools.search_nodes("proj", "keyword")
        included = tools.search_nodes("proj", "keyword", include_archived=True)
        assert default["entities"] == []
        assert {e["name"] for e in included["entities"]} == {"a"}

    def test_search_all_projects_forwards_include_archived(self, server_db: Storage) -> None:
        server_db.entities.create(
            "proj",
            [
                {
                    "name": "a",
                    "entityType": "task",
                    "observations": ["keyword"],
                    "status": "archived",
                }
            ],
        )
        default = tools.search_all_projects("keyword")["results"]
        included = tools.search_all_projects("keyword", include_archived=True)["results"]
        assert default == {}
        assert set(included) == {"proj"}


class TestSearchToolsObservationBudget:
    def _seed(self, server_db: Storage) -> None:
        server_db.entities.create(
            "proj",
            [{"name": "task/foo", "entityType": "task", "observations": ["aaa", "bbb", "ccc"]}],
        )

    def test_search_nodes_negative_returns_all(self, server_db: Storage) -> None:
        self._seed(server_db)
        entity = tools.search_nodes("proj", "foo", max_observation_chars=-1)["entities"][0]
        assert obs_contents(entity) == ["aaa", "bbb", "ccc"]

    def test_omitted_count_replaces_sentinel_observation(self, server_db: Storage) -> None:
        self._seed(server_db)
        entity = tools.search_nodes("proj", "foo", max_observation_chars=0)["entities"][0]
        assert obs_contents(entity) == ["aaa"]
        assert entity["omitted"] == 2

    def test_uninformative_fields_are_omitted(self, server_db: Storage) -> None:
        self._seed(server_db)
        entity = tools.search_nodes("proj", "foo", max_observation_chars=-1)["entities"][0]
        assert "vote_score" not in entity
        assert "status" not in entity
        assert "omitted" not in entity
        assert all("vote_score" not in o for o in entity["observations"])

    def test_search_nodes_small_budget_trims_with_sentinel(self, server_db: Storage) -> None:
        self._seed(server_db)
        entity = tools.search_nodes("proj", "foo", max_observation_chars=6)["entities"][0]
        assert obs_contents(entity) == ["aaa", "bbb"]

    def test_search_nodes_zero_keeps_only_top(self, server_db: Storage) -> None:
        self._seed(server_db)
        entity = tools.search_nodes("proj", "foo", max_observation_chars=0)["entities"][0]
        assert obs_contents(entity) == ["aaa"]

    def test_read_graph_small_budget_trims_with_sentinel(self, server_db: Storage) -> None:
        self._seed(server_db)
        entity = tools.read_graph("proj", max_observation_chars=6)["entities"][0]
        assert obs_contents(entity) == ["aaa", "bbb"]

    def test_read_graph_negative_returns_all(self, server_db: Storage) -> None:
        self._seed(server_db)
        entity = tools.read_graph("proj", max_observation_chars=-1)["entities"][0]
        assert obs_contents(entity) == ["aaa", "bbb", "ccc"]

    def test_search_all_projects_small_budget_trims_with_sentinel(self, server_db: Storage) -> None:
        self._seed(server_db)
        result = tools.search_all_projects("foo", max_observation_chars=6)
        entity = result["results"]["proj"]["entities"][0]
        assert obs_contents(entity) == ["aaa", "bbb"]

    def test_search_all_projects_negative_returns_all(self, server_db: Storage) -> None:
        self._seed(server_db)
        result = tools.search_all_projects("foo", max_observation_chars=-1)
        entity = result["results"]["proj"]["entities"][0]
        assert obs_contents(entity) == ["aaa", "bbb", "ccc"]


class TestGraphToolsObservationBudget:
    def _seed(self, server_db: Storage) -> None:
        server_db.entities.create(
            "proj",
            [
                {"name": "a", "entityType": "feature", "observations": ["aaa", "bbb", "ccc"]},
                {"name": "b", "entityType": "project", "observations": ["xxx", "yyy", "zzz"]},
            ],
        )
        server_db.relations.create("proj", [Relation(source="a", target="b", relation_type="belongs-to")])

    def _related(self, result: dict[str, object]) -> dict[str, object]:
        related = result["relatedEntities"]
        assert isinstance(related, list)
        return next(e for e in related if isinstance(e, dict))

    def test_get_entity_with_relations_compact_empties_both(self, server_db: Storage) -> None:
        self._seed(server_db)
        result = tools.get_entity_with_relations("proj", "a", compact=True)
        assert "observations" not in result["entity"]
        assert "observations" not in self._related(result)

    def test_get_entity_with_relations_small_budget_trims_both(self, server_db: Storage) -> None:
        self._seed(server_db)
        result = tools.get_entity_with_relations("proj", "a", max_observation_chars=6)
        assert obs_contents(result["entity"]) == ["aaa", "bbb"]
        assert obs_contents(self._related(result)) == ["xxx", "yyy"]

    def test_get_entity_with_relations_zero_keeps_only_top_both(self, server_db: Storage) -> None:
        self._seed(server_db)
        result = tools.get_entity_with_relations("proj", "a", max_observation_chars=0)
        assert obs_contents(result["entity"]) == ["aaa"]
        assert obs_contents(self._related(result)) == ["xxx"]

    def test_get_entity_with_relations_negative_returns_all_for_the_named_entity(self, server_db: Storage) -> None:
        self._seed(server_db)
        result = tools.get_entity_with_relations("proj", "a", max_observation_chars=-1)
        assert obs_contents(result["entity"]) == ["aaa", "bbb", "ccc"]
        assert "omitted" not in result["entity"]

    def test_get_entity_with_relations_negative_keeps_the_default_budget_for_related_entities(
        self, server_db: Storage
    ) -> None:
        big = "x" * (get_max_observation_chars() // 2 + 1)
        server_db.entities.create(
            "proj",
            [
                {"name": "a", "entityType": "feature", "observations": [big, big]},
                {"name": "b", "entityType": "project", "observations": [big, big]},
            ],
        )
        server_db.relations.create("proj", [Relation(source="a", target="b", relation_type="belongs-to")])
        result = tools.get_entity_with_relations("proj", "a", max_observation_chars=-1)
        assert len(obs_contents(result["entity"])) == 2
        assert len(obs_contents(self._related(result))) == 1
        assert self._related(result)["omitted"] == 1

    def test_get_entity_with_relations_filtered_compact_empties_both(self, server_db: Storage) -> None:
        self._seed(server_db)
        result = tools.get_entity_with_relations("proj", "a", entityType="project", compact=True)
        assert "observations" not in result["entity"]
        assert "observations" not in self._related(result)

    def test_get_entity_with_relations_filtered_small_budget_trims_both(self, server_db: Storage) -> None:
        self._seed(server_db)
        result = tools.get_entity_with_relations("proj", "a", entityType="project", max_observation_chars=6)
        assert obs_contents(result["entity"]) == ["aaa", "bbb"]
        assert obs_contents(self._related(result)) == ["xxx", "yyy"]


class TestImplicitUsefulnessAutoVote:
    def test_search_then_edit_raises_vote_score_by_one(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "task/a", "entityType": "task", "observations": ["needle"]}])

        tools.search_nodes("proj", "needle")
        tools.add_observations("proj", "task/a", ["follow-up"])

        assert server_db.reads.get_entity("proj", "task/a").vote_score == 1

    def test_edit_without_prior_search_does_not_vote(self, server_db: Storage) -> None:
        server_db.entities.create("proj", [{"name": "task/a", "entityType": "task", "observations": ["needle"]}])

        tools.add_observations("proj", "task/a", ["follow-up"])

        assert server_db.reads.get_entity("proj", "task/a").vote_score == 0


class TestSweepLoop:
    def test_cancels_cleanly_and_runs_repeatedly(self, server_db: Storage, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(server, "get_sweep_interval_seconds", lambda: 0.0)
        calls: list[bool] = []
        monkeypatch.setattr(server_db.maintenance, "run_sweeps", lambda: calls.append(True))

        async def drive() -> None:
            task = asyncio.create_task(server._sweep_loop())
            await asyncio.sleep(0.05)
            task.cancel()
            await task

        with pytest.raises(asyncio.CancelledError):
            asyncio.run(drive())
        assert len(calls) >= 2

    def test_exception_from_one_iteration_does_not_kill_the_loop(
        self, server_db: Storage, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(server, "get_sweep_interval_seconds", lambda: 0.0)
        calls: list[bool] = []

        def _run_sweeps() -> None:
            calls.append(True)
            if len(calls) == 1:
                raise RuntimeError("boom")

        monkeypatch.setattr(server_db.maintenance, "run_sweeps", _run_sweeps)

        async def drive() -> None:
            task = asyncio.create_task(server._sweep_loop())
            await asyncio.sleep(0.05)
            task.cancel()
            await task

        with pytest.raises(asyncio.CancelledError):
            asyncio.run(drive())
        assert len(calls) >= 2


class TestBackupLoop:
    def test_cancels_cleanly_and_backs_up_repeatedly(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(server, "get_backup_interval_seconds", lambda: 0.0)
        calls: list[bool] = []
        monkeypatch.setattr(server.backup, "backup_database", lambda: calls.append(True))

        async def drive() -> None:
            task = asyncio.create_task(server._backup_loop())
            await asyncio.sleep(0.05)
            task.cancel()
            await task

        with pytest.raises(asyncio.CancelledError):
            asyncio.run(drive())
        assert len(calls) >= 2

    def test_exception_from_one_iteration_does_not_kill_the_loop(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(server, "get_backup_interval_seconds", lambda: 0.0)
        calls: list[bool] = []

        def _backup_database() -> None:
            calls.append(True)
            if len(calls) == 1:
                raise OSError("disk full")

        monkeypatch.setattr(server.backup, "backup_database", _backup_database)
        monkeypatch.setattr(server.logger, "exception", lambda *_args, **_kwargs: None)

        async def drive() -> None:
            task = asyncio.create_task(server._backup_loop())
            await asyncio.sleep(0.05)
            task.cancel()
            await task

        with pytest.raises(asyncio.CancelledError):
            asyncio.run(drive())
        assert len(calls) >= 2


class TestServe:
    @staticmethod
    def _wire_serve(monkeypatch: pytest.MonkeyPatch, started: list[str]) -> None:
        async def fake_sweep_loop() -> None:
            started.append("sweeping")
            await asyncio.sleep(3600)

        async def fake_serve_http(_: uvicorn.Server) -> None:
            await asyncio.sleep(0.02)

        monkeypatch.setattr(server, "_sweep_loop", fake_sweep_loop)
        monkeypatch.setattr(uvicorn.Server, "serve", fake_serve_http)

    def test_starts_and_cancels_sweep_loop(self, monkeypatch: pytest.MonkeyPatch) -> None:
        started: list[str] = []
        self._wire_serve(monkeypatch, started)
        asyncio.run(server._serve())
        assert started == ["sweeping"]

    def test_starts_backup_loop_only_when_enabled(self, monkeypatch: pytest.MonkeyPatch) -> None:
        started: list[str] = []
        self._wire_serve(monkeypatch, started)

        async def fake_backup_loop() -> None:
            started.append("backing up")
            await asyncio.sleep(3600)

        monkeypatch.setattr(server, "_backup_loop", fake_backup_loop)
        monkeypatch.setenv("MCP_MEMORY_BACKUP_ENABLED", "false")
        asyncio.run(server._serve())
        assert started == ["sweeping"]

        started.clear()
        monkeypatch.setenv("MCP_MEMORY_BACKUP_ENABLED", "true")
        asyncio.run(server._serve())
        assert sorted(started) == ["backing up", "sweeping"]

    def test_serves_on_the_configured_port(self, monkeypatch: pytest.MonkeyPatch) -> None:
        served: list[uvicorn.Config] = []

        async def fake_serve_http(http_server: uvicorn.Server) -> None:
            served.append(http_server.config)

        async def fake_sweep_loop() -> None:
            await asyncio.sleep(3600)

        monkeypatch.setenv("MCP_MEMORY_PORT", "8123")
        monkeypatch.setattr(server, "_sweep_loop", fake_sweep_loop)
        monkeypatch.setattr(uvicorn.Server, "serve", fake_serve_http)
        asyncio.run(server._serve())
        assert [config.port for config in served] == [8123]


def test_warns_about_unread_variables(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    monkeypatch.setenv("MCP_DREAM_ENABLED", "true")
    with caplog.at_level("WARNING", logger="mcp-memory"):
        server._warn_unread_env_names()
    assert "MCP_DREAM_ENABLED" in caplog.text
