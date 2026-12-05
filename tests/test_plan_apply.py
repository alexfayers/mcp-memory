"""Tests for applying the safe steps of an audit plan."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
import os
import shutil
import subprocess
from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest

from mcp_memory import api, github_issues, plan_apply
from mcp_memory.git_read import GitReader
from mcp_memory.plan_apply import apply_safe_steps, archive_stale, resolve_done_tasks

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from mcp_memory.storage import Storage


def _step(tool: str, arguments: dict[str, object], *, needs_review: bool = False) -> dict[str, object]:
    return {"tool": tool, "arguments": arguments, "reason": "because", "needs_review": needs_review}


def _rename(old_name: str, new_name: str, *, needs_review: bool = False) -> dict[str, object]:
    return _step(
        "rename_entity", {"project": "proj", "old_name": old_name, "new_name": new_name}, needs_review=needs_review
    )


def _add(store: Storage, *names: str) -> None:
    store.entities.create("proj", [{"name": n, "entityType": "task", "observations": ["x"]} for n in names])


class TestApplySafeSteps:
    def test_applies_each_safe_tool_and_reports_lines(self, store: Storage) -> None:
        _add(store, "project/proj", "Dup", "task/Dup", "Plain", "feature/f")
        relation = {"source": "feature/f", "relationType": "belongs-to", "target": "project/proj"}
        steps = [
            _step("merge_entities", {"project": "proj", "source": "Dup", "target": "task/Dup"}),
            _rename("Plain", "task/Plain"),
            _step("create_relations", {"project": "proj", "relations": [relation]}),
        ]

        assert apply_safe_steps(store, steps) == [
            "[proj/Dup] - merged into task/Dup: because (auto)",
            "[proj/Plain] - renamed to task/Plain: because (auto)",
            "[proj/feature/f] - linked belongs-to -> project/proj: because (auto)",
        ]

    def test_skips_review_steps_and_rejected_steps_without_blocking_the_rest(self, store: Storage) -> None:
        _add(store, "Plain")
        steps = [
            _rename("Plain", "x/Plain", needs_review=True),
            _rename("Missing", "task/Missing"),
            _rename("Plain", "task/Plain"),
        ]

        assert apply_safe_steps(store, steps) == ["[proj/Plain] - renamed to task/Plain: because (auto)"]


def test_archive_stale_does_nothing_when_disabled(
    settings: Callable[..., None], store: Storage, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings(archive_enabled=False)
    _add(store, "task/old")
    store.entities.set_status("proj", "task/old", "resolved")
    with store.connection.transaction():
        store.connection.write("UPDATE entities SET updated_at = datetime('now', '-400 days')")

    assert archive_stale(store) == []


def _age(store: Storage, days: int) -> None:
    with store.connection.transaction():
        store.connection.write(f"UPDATE entities SET updated_at = datetime('now', '-{days} days')")


def test_archive_stale_leaves_a_stale_planned_task_for_review(store: Storage) -> None:
    store.entities.create(
        "proj", [{"name": "task/old", "entityType": "task", "observations": ["x"], "status": "planned"}]
    )
    _age(store, 400)

    assert archive_stale(store) == []
    assert store.reads.get_entity("proj", "task/old").status == "planned"


def _git(repo: Path, *args: str, env: dict[str, str] | None = None) -> str:
    command = [str(shutil.which("git")), "-C", str(repo), *args]
    environ = None if env is None else {**os.environ, **env}
    return subprocess.run(command, check=True, capture_output=True, text=True, env=environ).stdout.strip()


def _commit(repo: Path, message: str, *, date: str | None = None) -> str:
    env = None if date is None else {"GIT_COMMITTER_DATE": date}
    _git(repo, "commit", "--allow-empty", "-q", "-m", message, env=env)
    return _git(repo, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    path = tmp_path / "repo"
    path.mkdir()
    _git(path, "init", "-q", "-b", "main")
    _git(path, "config", "user.email", "t@example.com")
    _git(path, "config", "user.name", "t")
    _commit(path, "chore: start")
    return path


def _task(
    store: Storage,
    observation: str,
    *,
    name: str = "task/t",
    status: str = "planned",
    location: str | None = None,
    project: str = "proj",
) -> None:
    entity: dict[str, object] = {"name": name, "entityType": "task", "observations": [observation], "status": status}
    if location is not None:
        entity["location"] = location
    store.entities.create(project, [entity])
    with store.connection.transaction():
        store.connection.write(
            "UPDATE entities SET created_at = datetime('now', '-1 minute') "
            "WHERE name = ? AND project_id = (SELECT id FROM projects WHERE name = ?)",
            (name, project),
        )


def _origin(repo: Path) -> Path:
    _git(repo, "remote", "add", "origin", "https://github.com/acme/prompts.git")
    return repo


_PR = "https://github.com/acme/prompts/pull/12"
_REAL_GH = github_issues._gh


def _issues(monkeypatch: pytest.MonkeyPatch, **states: str) -> list[tuple[str, ...]]:
    """Answer gh issue reads from states, keyed by issue number, and record each call."""
    calls: list[tuple[str, ...]] = []

    def gh(*args: str) -> str:
        calls.append(args)
        return states.get("n" + args[1].rsplit("/", 1)[-1], "")

    monkeypatch.setattr(github_issues, "_gh", gh)
    return calls


class TestResolveByIssueOrTitle:
    def test_resolves_a_task_whose_issue_closed_as_completed(
        self, store: Storage, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _issues(monkeypatch, n7="closed completed")
        _task(store, "Tracked in https://github.com/acme/prompts/issues/7.")

        assert resolve_done_tasks(store) == [
            "[proj/task/t] - resolved: issue acme/prompts#7 closed as completed (auto)"
        ]

    @pytest.mark.parametrize("state", ["open ", "closed not_planned", ""])
    def test_keeps_a_task_whose_issue_is_not_completed(
        self, store: Storage, monkeypatch: pytest.MonkeyPatch, state: str
    ) -> None:
        _issues(monkeypatch, n7=state)
        _task(store, "Tracked in acme/prompts#7.")

        assert resolve_done_tasks(store) == []

    def test_keeps_a_task_whose_issue_follows_a_reference_word(
        self, store: Storage, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        calls = _issues(monkeypatch, n7="closed completed")
        _task(store, "Blocked by acme/prompts#7.")

        assert (resolve_done_tasks(store), calls) == ([], [])

    def test_keeps_a_task_naming_two_prs_even_when_its_issue_completed(
        self, store: Storage, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _issues(monkeypatch, n7="closed completed")
        _task(store, f"Opened {_PR} and https://github.com/acme/prompts/pull/13. Tracked in acme/prompts#7.")

        assert resolve_done_tasks(store) == []

    def test_reads_no_git_for_a_task_resolved_by_its_issue(
        self, store: Storage, repo: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        store.projects.add_path("proj", str(repo))
        _issues(monkeypatch, n7="closed completed")
        _task(store, "Tracked in acme/prompts#7.")
        git_calls: list[tuple[str, ...]] = []
        monkeypatch.setattr(GitReader, "__call__", lambda _self, _directory, *args, **_kw: git_calls.append(args) or "")

        assert len(resolve_done_tasks(store)) == 1
        assert git_calls == []

    def test_reads_each_issue_once_across_a_shared_pass(self, store: Storage, monkeypatch: pytest.MonkeyPatch) -> None:
        calls = _issues(monkeypatch, n7="open ")
        _task(store, "Tracked in acme/prompts#7.")
        _task(store, "Also acme/prompts#7.", name="task/u")
        issues = github_issues.IssueStates()

        resolve_done_tasks(store, issues=issues)
        resolve_done_tasks(store, issues=issues)

        assert len(calls) == 1

    def test_resolves_a_task_a_merged_pr_title_names(self, store: Storage, repo: Path) -> None:
        store.projects.add_path("proj", str(repo))
        _commit(repo, "feat(cli): remove cline frontend (#12)")
        _task(store, "Drop it.", name="task/remove-cline-frontend")

        assert resolve_done_tasks(store) == [
            "[proj/task/remove-cline-frontend] - resolved: PR #12 title matches, merged on main (auto)"
        ]

    def test_resolves_a_task_a_merged_pr_branch_names(self, store: Storage, repo: Path) -> None:
        store.projects.add_path("proj", str(repo))
        _commit(repo, "Merge pull request #12 from acme/alex/remove-cline-frontend")
        _task(store, "Drop it.", name="task/remove-cline-frontend")

        assert resolve_done_tasks(store) == [
            "[proj/task/remove-cline-frontend] - resolved: PR #12 title matches, merged on main (auto)"
        ]

    def test_keeps_a_task_two_merged_pr_titles_name(self, store: Storage, repo: Path) -> None:
        store.projects.add_path("proj", str(repo))
        _commit(repo, "feat: remove cline frontend (#12)")
        _commit(repo, "fix: remove cline frontend (#13)")
        _task(store, "Drop it.", name="task/remove-cline-frontend")

        assert resolve_done_tasks(store) == []


class TestIssueStates:
    @pytest.mark.parametrize(
        ("text", "issue"),
        [
            ("Tracked in https://github.com/Acme/Prompts/issues/7.", "acme/prompts#7"),
            ("Tracked in acme/prompts#7 and acme/prompts#8.", None),
            ("See acme/prompts#7.", None),
            ("Fix acme/prompts#7. See acme/prompts#8.", "acme/prompts#7"),
        ],
    )
    def test_task_issue_names_its_one_own_issue(self, text: str, issue: str | None) -> None:
        assert github_issues.task_issue(text) == issue

    def test_reads_nothing_when_gh_is_missing(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(github_issues, "_gh", _REAL_GH)
        monkeypatch.setattr(github_issues.shutil, "which", lambda _: None)

        assert github_issues.IssueStates()("acme/prompts#7") is None

    def test_reads_nothing_past_the_budget(self, monkeypatch: pytest.MonkeyPatch) -> None:
        calls = _issues(monkeypatch, n7="open ")
        monkeypatch.setattr(github_issues, "_GH_BUDGET_SECONDS", -1)

        assert (github_issues.IssueStates()("acme/prompts#7"), calls) == (None, [])

    def test_starts_the_budget_at_the_first_read(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _issues(monkeypatch, n7="open ")
        clock = SimpleNamespace(monotonic=lambda: 0.0)
        monkeypatch.setattr(github_issues, "time", clock)
        states = github_issues.IssueStates()
        clock.monotonic = lambda: 100.0

        assert states("acme/prompts#7") == "open"

    @pytest.mark.parametrize(
        ("out", "state"), [("open ", "open"), ("closed completed", "completed"), ("closed ", "closed"), ("", None)]
    )
    def test_maps_gh_output_to_a_state(self, monkeypatch: pytest.MonkeyPatch, out: str, state: str | None) -> None:
        _issues(monkeypatch, n7=out)

        assert github_issues.IssueStates()("acme/prompts#7") == state


class TestResolveDoneTasks:
    def test_resolves_a_task_whose_pr_merged(self, store: Storage, repo: Path) -> None:
        store.projects.add_path("proj", str(_origin(repo)))
        _commit(repo, "feat: thing (#12)")
        _task(store, f"Opened {_PR}.")

        assert resolve_done_tasks(store) == ["[proj/task/t] - resolved: PR #12 merged on main (auto)"]
        assert store.reads.get_entity("proj", "task/t").status == "resolved"

    def test_resolves_a_task_whose_pr_a_merge_commit_landed(self, store: Storage, repo: Path) -> None:
        store.projects.add_path("proj", str(_origin(repo)))
        _commit(repo, "Merge pull request #12 from acme/side")
        _task(store, f"Opened {_PR}.")

        assert resolve_done_tasks(store) == ["[proj/task/t] - resolved: PR #12 merged on main (auto)"]

    @pytest.mark.parametrize(
        "origin",
        [
            "https://github.com/acme/prompts.git",
            "git@github.com:acme/prompts.git",
            "ssh://git@github.com:22/Acme/Prompts",
        ],
    )
    def test_resolves_a_pr_url_naming_the_origin(self, store: Storage, repo: Path, origin: str) -> None:
        _git(repo, "remote", "add", "origin", origin)
        store.projects.add_path("proj", str(repo))
        _commit(repo, "feat: thing (#12)")
        _task(store, f"Opened {_PR}.")

        assert resolve_done_tasks(store) == ["[proj/task/t] - resolved: PR #12 merged on main (auto)"]

    @pytest.mark.parametrize(
        "url",
        [
            "https://gitlab.com/acme/prompts/pull/12",
            "https://github.example.com/acme/prompts/pull/12",
            "https://github.com/acme/hooks/pull/12",
            "https://github.com/other/prompts/pull/12",
        ],
    )
    def test_keeps_a_task_whose_pr_url_names_no_registered_origin(self, store: Storage, repo: Path, url: str) -> None:
        store.projects.add_path("proj", str(_origin(repo)))
        _commit(repo, "feat: thing (#12)")
        _task(store, f"Opened {url}.")

        assert resolve_done_tasks(store) == []

    def test_keeps_a_task_whose_pr_url_names_a_repo_with_no_origin(self, store: Storage, repo: Path) -> None:
        store.projects.add_path("proj", str(repo))
        _commit(repo, "feat: thing (#12)")
        _task(store, f"Opened {_PR}.")

        assert resolve_done_tasks(store) == []

    @pytest.mark.parametrize(
        ("message", "observation"),
        [
            ("feat: thing (#12)", "PR #12 is ready."),
            ("feat: thing (#12)", "Ready: acme/prompts#12."),
            ("fix: thing\n\nCloses #12", "Goal: fix issue #12."),
            ("fix: thing\n\nCloses #12", "Filed https://github.com/acme/prompts/issues/12."),
        ],
    )
    def test_ignores_pr_and_issue_cites_that_are_no_pr_url(
        self, store: Storage, repo: Path, message: str, observation: str
    ) -> None:
        store.projects.add_path("proj", str(_origin(repo)))
        _commit(repo, message)
        _task(store, observation)

        assert resolve_done_tasks(store) == []

    @pytest.mark.parametrize("observation", [f"Depends on {_PR}.", f"Blocked by {_PR}."])
    def test_keeps_a_task_whose_pr_url_follows_a_reference_word(
        self, store: Storage, repo: Path, observation: str
    ) -> None:
        store.projects.add_path("proj", str(_origin(repo)))
        _commit(repo, "feat: thing (#12)")
        _task(store, observation)

        assert resolve_done_tasks(store) == []

    def test_resolves_its_own_pr_url_beside_a_referenced_one(self, store: Storage, repo: Path) -> None:
        store.projects.add_path("proj", str(_origin(repo)))
        _commit(repo, "feat: thing (#12)")
        _task(store, f"Opened {_PR}. See https://github.com/acme/prompts/pull/9 for context.")

        assert resolve_done_tasks(store) == ["[proj/task/t] - resolved: PR #12 merged on main (auto)"]

    def test_keeps_a_task_whose_commit_landed_before_the_task_existed(self, store: Storage, repo: Path) -> None:
        sha = _commit(repo, "feat: introduce the bug", date=(datetime.now(UTC) - timedelta(hours=12)).isoformat())
        _task(store, f"Bug from commit {sha[:9]}.", location=str(repo))

        assert resolve_done_tasks(store) == []

    def test_reads_each_repo_since_its_own_oldest_task(
        self, store: Storage, repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        other = tmp_path / "other"
        _git(tmp_path, "clone", "-q", str(repo), str(other))
        _task(store, "Commit abc1234 pushed.", location=str(repo))
        _task(store, "Commit abc1234 pushed.", name="task/u", location=str(other))
        with store.connection.transaction():
            store.connection.write("UPDATE entities SET created_at = '2020-01-01 00:00:00' WHERE name = 'task/t'")
        sinces: list[str] = []
        read = GitReader.__call__

        def spy(self: GitReader, directory: Path | str, *args: str, stdin: str | None = None) -> str:
            sinces.extend(arg for arg in args if arg.startswith("--since="))
            return read(self, directory, *args, stdin=stdin)

        monkeypatch.setattr(GitReader, "__call__", spy)
        created = datetime.fromisoformat(str(store.reads.get_entity("proj", "task/u").created_at))
        newest = (created.replace(tzinfo=UTC) - timedelta(days=1)).isoformat()

        resolve_done_tasks(store)

        assert sorted(sinces) == sorted(["--since=2019-12-31T00:00:00+00:00", f"--since={newest}"])

    def test_resolves_from_a_named_commit_on_the_task_location_repo(self, store: Storage, repo: Path) -> None:
        sha = _commit(repo, "feat: direct commit")
        _task(store, f"Landed as commit {sha[:9]}.", location=str(repo))

        assert resolve_done_tasks(store) == [f"[proj/task/t] - resolved: commit {sha[:9]} on main (auto)"]

    def test_names_the_origin_default_branch_it_read(self, store: Storage, repo: Path, tmp_path: Path) -> None:
        sha = _commit(repo, "feat: thing")
        clone = tmp_path / "clone"
        _git(tmp_path, "clone", "-q", str(repo), str(clone))
        _git(clone, "switch", "-q", "-c", "side")
        store.projects.add_path("proj", str(clone))
        _task(store, f"Pushed commit {sha[:9]}.")

        assert resolve_done_tasks(store) == [f"[proj/task/t] - resolved: commit {sha[:9]} on origin/main (auto)"]

    def test_skips_a_repo_on_a_side_branch_with_no_origin(self, store: Storage, repo: Path) -> None:
        _git(repo, "switch", "-q", "-c", "side")
        sha = _commit(repo, "feat: unmerged")
        store.projects.add_path("proj", str(repo))
        _task(store, f"Pushed commit {sha[:9]}.")

        assert resolve_done_tasks(store) == []

    def test_keeps_a_task_whose_pr_is_only_on_a_side_branch(self, store: Storage, repo: Path) -> None:
        store.projects.add_path("proj", str(_origin(repo)))
        _git(repo, "switch", "-q", "-c", "side")
        _commit(repo, "feat: unmerged (#12)")
        _git(repo, "switch", "-q", "main")
        _task(store, f"Opened {_PR}.")

        assert resolve_done_tasks(store) == []
        assert store.reads.get_entity("proj", "task/t").status == "planned"

    def test_keeps_a_task_whose_commit_is_only_on_a_side_branch(self, store: Storage, repo: Path) -> None:
        store.projects.add_path("proj", str(repo))
        _git(repo, "switch", "-q", "-c", "side")
        side = _commit(repo, "feat: unmerged")
        _git(repo, "switch", "-q", "main")
        _task(store, f"Pushed commit {side[:9]}.")

        assert resolve_done_tasks(store) == []

    def test_keeps_a_task_whose_pr_number_is_only_in_a_commit_body(self, store: Storage, repo: Path) -> None:
        store.projects.add_path("proj", str(_origin(repo)))
        _commit(repo, "chore: tidy\n\nAlso touched the code from (#12)")
        _task(store, f"Opened {_PR}.")

        assert resolve_done_tasks(store) == []

    @pytest.mark.parametrize(
        "revert",
        [
            'Revert "Merge pull request #12 from acme/side"',
            'Revert "feat: thing (#12)" (#14)',
            "revert: feat: thing (#14)\n\nThis reverts commit {sha}.",
        ],
    )
    def test_keeps_a_task_whose_pr_was_reverted(self, store: Storage, repo: Path, revert: str) -> None:
        store.projects.add_path("proj", str(_origin(repo)))
        sha = _commit(repo, "Merge pull request #12 from acme/side" if "Merge" in revert else "feat: thing (#12)")
        _commit(repo, revert.format(sha=sha))
        _task(store, f"Opened {_PR}.")

        assert resolve_done_tasks(store) == []

    def test_keeps_a_task_whose_commit_a_pr_revert_undid(self, store: Storage, repo: Path) -> None:
        store.projects.add_path("proj", str(_origin(repo)))
        sha = _commit(repo, "feat: thing (#12)")
        _commit(repo, 'Revert "feat: thing (#12)" (#14)\n\nReverts acme/prompts#12')
        _task(store, f"Pushed commit {sha[:9]}.")

        assert resolve_done_tasks(store) == []

    def test_skips_a_missing_location_that_is_no_file(self, store: Storage, repo: Path) -> None:
        sha = _commit(repo, "feat: thing")
        _task(store, f"Pushed commit {sha[:9]}.", location=str(repo / "gone"))

        assert resolve_done_tasks(store) == []

    def test_keeps_a_task_whose_pr_is_in_another_projects_repo(
        self, store: Storage, repo: Path, tmp_path: Path
    ) -> None:
        store.projects.add_path("proj", str(_origin(repo)))
        hooks = tmp_path / "hooks"
        hooks.mkdir()
        _git(hooks, "init", "-q", "-b", "main")
        _git(hooks, "config", "user.email", "t@example.com")
        _git(hooks, "config", "user.name", "t")
        _git(hooks, "remote", "add", "origin", "git@github.com:acme/hooks.git")
        _commit(hooks, "feat: thing (#12)")
        store.projects.add_path("other", str(hooks))
        _task(store, "Opened https://github.com/acme/hooks/pull/12.")

        assert resolve_done_tasks(store) == []

    @pytest.mark.parametrize(
        "observation",
        [f"Opened {_PR} and https://github.com/acme/prompts/pull/13.", f"Opened {_PR} as commit {{sha}}."],
    )
    def test_keeps_a_task_naming_more_than_one_piece_of_work(
        self, store: Storage, repo: Path, observation: str
    ) -> None:
        store.projects.add_path("proj", str(_origin(repo)))
        sha = _commit(repo, "feat: thing (#12)")
        _commit(repo, "feat: other (#13)")
        _task(store, observation.format(sha=sha[:9]))

        assert resolve_done_tasks(store) == []

    def test_checks_only_the_repo_holding_the_location(self, store: Storage, repo: Path, tmp_path: Path) -> None:
        store.projects.add_path("proj", str(repo))
        sha = _commit(repo, "feat: thing")
        other = tmp_path / "other"
        other.mkdir()
        _git(other, "init", "-q", "-b", "main")
        _task(store, f"Pushed commit {sha[:9]}.", location=str(other))

        assert resolve_done_tasks(store) == []

    def test_reads_a_commit_message_that_is_not_utf8(self, store: Storage, repo: Path, tmp_path: Path) -> None:
        store.projects.add_path("proj", str(_origin(repo)))
        message = tmp_path / "message"
        message.write_bytes(b"feat: caf\xe9 (#12)\n")
        _git(repo, "commit", "--allow-empty", "-q", "-F", str(message))
        _task(store, f"Opened {_PR}.")

        assert resolve_done_tasks(store) == ["[proj/task/t] - resolved: PR #12 merged on main (auto)"]

    def test_limits_to_one_project(self, store: Storage, repo: Path) -> None:
        sha = _commit(repo, "feat: thing")
        _task(store, f"Pushed commit {sha[:9]}.", location=str(repo))
        _task(store, f"Pushed commit {sha[:9]}.", name="task/o", location=str(repo), project="other")

        assert resolve_done_tasks(store, "other") == [f"[other/task/o] - resolved: commit {sha[:9]} on main (auto)"]
        assert store.reads.get_entity("proj", "task/t").status == "planned"

    def test_skips_a_task_the_graph_rejects(self, store: Storage, repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        store.projects.add_path("proj", str(_origin(repo)))
        _commit(repo, "feat: thing (#12)")
        _task(store, f"Opened {_PR}.")
        _task(store, f"Pushed {_PR}.", name="task/u")

        def set_status(project: str, name: str, status: str) -> None:
            if name == "task/t":
                raise ValueError(name)

        monkeypatch.setattr(store.entities, "set_status", set_status)

        assert resolve_done_tasks(store) == ["[proj/task/u] - resolved: PR #12 merged on main (auto)"]

    def test_keeps_a_task_whose_pr_merged_before_the_task_existed(self, store: Storage, repo: Path) -> None:
        store.projects.add_path("proj", str(_origin(repo)))
        _task(store, "Planned long ago.", name="task/old")
        with store.connection.transaction():
            store.connection.write("UPDATE entities SET created_at = '2019-01-01 00:00:00'")
        _commit(repo, "feat: old thing (#12)", date="2020-01-01T00:00:00Z")
        _task(store, f"Opened {_PR}.")

        assert resolve_done_tasks(store) == []

    def test_skips_a_task_with_a_bad_creation_date(self, store: Storage, repo: Path) -> None:
        store.projects.add_path("proj", str(_origin(repo)))
        _commit(repo, "feat: thing (#12)")
        _task(store, f"Opened {_PR}.")
        _task(store, f"Pushed {_PR}.", name="task/u")
        with store.connection.transaction():
            store.connection.write("UPDATE entities SET created_at = 'not a date' WHERE name = 'task/t'")

        assert resolve_done_tasks(store) == ["[proj/task/u] - resolved: PR #12 merged on main (auto)"]

    def test_skips_every_repo_past_the_git_budget(
        self, store: Storage, repo: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(plan_apply, "_GIT_BUDGET_SECONDS", 0)
        store.projects.add_path("proj", str(_origin(repo)))
        _commit(repo, "feat: thing (#12)")
        _task(store, f"Opened {_PR}.")

        assert resolve_done_tasks(store) == []

    def test_ignores_resolved_tasks_and_paths_that_are_not_git(
        self, store: Storage, repo: Path, tmp_path: Path
    ) -> None:
        store.projects.add_path("proj", str(tmp_path / "missing"))
        sha = _commit(repo, "feat: thing")
        _task(store, f"Pushed commit {sha[:9]}.", location=str(repo), status="resolved")
        _task(store, f"Pushed commit {sha[:9]}.", name="task/u")

        assert resolve_done_tasks(store) == []


def test_audit_apply_does_not_archive_a_task_it_just_resolved(
    settings: Callable[..., None], store: Storage, repo: Path
) -> None:
    settings(archive_enabled=True)
    store.projects.add_path("proj", str(_origin(repo)))
    _commit(repo, "feat: thing (#12)")
    _task(store, f"Opened {_PR}.")
    _age(store, 400)

    api._audit(store, {"project": "proj", "plan": False, "apply": True})

    assert store.reads.get_entity("proj", "task/t").status == "resolved"
