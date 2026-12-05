"""Apply the deterministic, needs_review-false steps of an audit plan without a model."""

from __future__ import annotations

import bisect
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
import logging
from pathlib import Path
import re
import time
from typing import TYPE_CHECKING, cast

from .config import get_archive_enabled
from .git_read import GitReader
from .github_issues import IssueStates, is_own, task_issue
from .models import Relation

if TYPE_CHECKING:
    from .storage import Storage

logger = logging.getLogger("mcp-memory")

# A local git read must never stall a dream.
_GIT_TIMEOUT_SECONDS = 10
# All git reads of one pass stop after this, so the pass fits in the CLI's API timeout.
_GIT_BUDGET_SECONDS = 30
# Each git log record holds sha, date, subject and body.
_LOG_FIELDS = 4
# Default branches, most trusted first. A local branch counts only while checked out.
_REMOTE_DEFAULTS = ("origin/HEAD", "origin/main", "origin/master")
_LOCAL_DEFAULTS = ("main", "master")
# A task cites its own PR as a pull URL and a commit as "commit <sha>".
_TASK_PULL = re.compile(r"https?://([^\s/]+)/([\w.-]+/[\w.-]+)/pull/(\d+)\b")
_TASK_COMMIT = re.compile(r"\bcommit ([0-9a-f]{7,40})\b", re.IGNORECASE)
# A task's PR may merge up to this long before the task was recorded. Its commit may not.
_PR_SLACK = timedelta(days=1)
# A merge names its PR as a trailing "(#N)" or "Merge pull request #N".
_MERGED_PR = re.compile(r"\(#(\d+)\)$|^Merge pull request #(\d+)\b")
# The words of a merged PR: its title without the conventional type and PR number, or its branch's last part.
_PR_WORDS = re.compile(r"^Merge pull request #\d+ from \S*?([^/\s]+)$|^(?:\w+(?:\([^)]*\))?!?:\s*)?(.+?)\s*\(#\d+\)$")
_REVERTED_SHA = re.compile(r"\bThis reverts commit ([0-9a-f]{40})\b")
_ORIGIN = re.compile(r"^(?:[\w+.-]+://)?(?:[^@/\s]+@)?([^/:\s]+)(?::\d+)?[:/]([\w.-]+/[\w.-]+?)(?:\.git)?/?$")

Step = dict[str, object]


def _apply_step(db: Storage, step: Step) -> str:
    """Run one safe plan step and return its audit line, raising ValueError when the graph rejects it."""
    tool = step["tool"]
    args = cast("dict[str, object]", step["arguments"])
    project = cast("str", args["project"])
    reason = cast("str", step["reason"])
    if tool == "merge_entities":
        source, target = cast("str", args["source"]), cast("str", args["target"])
        db.entities.merge(project, source, target)
        return f"[{project}/{source}] - merged into {target}: {reason} (auto)"
    if tool == "rename_entity":
        old_name, new_name = cast("str", args["old_name"]), cast("str", args["new_name"])
        db.entities.rename(project, old_name, new_name)
        return f"[{project}/{old_name}] - renamed to {new_name}: {reason} (auto)"
    if tool == "create_relations":
        relations = cast("list[dict[str, str]]", args["relations"])
        db.relations.create(project, [Relation(r["source"], r["target"], r["relationType"]) for r in relations])
        return "\n".join(
            f"[{project}/{r['source']}] - linked {r['relationType']} -> {r['target']}: {reason} (auto)"
            for r in relations
        )
    if tool == "edit_observation":
        name, new_text = cast("str", args["entityName"]), cast("str", args["newText"])
        db.observations.edit(project, name, cast("str", args["observationHash"]), new_text)
        return f"[{project}/{name}] - relabelled observation: {new_text} (auto)"
    raise ValueError(f"Unsupported plan step tool '{tool}'")


def apply_safe_steps(db: Storage, steps: list[Step]) -> list[str]:
    """Apply every step with needs_review false, returning one audit line per change.

    A step the graph rejects is logged and skipped, so one stale step never blocks the rest.
    """
    lines: list[str] = []
    for step in steps:
        if step["needs_review"]:
            continue
        try:
            lines.append(_apply_step(db, step))
        except ValueError:
            logger.warning("skipped safe plan step %s", step, exc_info=True)
    return lines


def archive_stale(db: Storage, project: str | None = None) -> list[str]:
    """Archive stale resolved entities (of one project, or all) when enabled, returning one audit line each."""
    if not get_archive_enabled():
        return []
    return [
        f"[{project}/{name}] - archived: {status} and untouched past the archive window (auto)"
        for project, name, status in db.maintenance.archive_stale_entities(project=project)
    ]


@dataclass(frozen=True)
class _Pull:
    """A PR a task names by URL, with the host/owner/repo it lives in."""

    number: str
    origin: str


class _History:
    """The commits and merged PRs on one repo's default branch."""

    def __init__(self, log: str, origin: str | None, ref: str) -> None:
        self.origin, self.ref = origin, ref
        added: dict[str, tuple[datetime, set[str]]] = {}
        reverted: set[str] = set()
        undone: set[str] = set()
        titles: dict[str, set[str]] = {}
        for commit in log.split("\x1e"):
            fields = commit.strip("\n").split("\0")
            if len(fields) != _LOG_FIELDS:
                continue
            sha, date, subject, body = fields
            if re.match(r"revert\b", subject, re.IGNORECASE) or _REVERTED_SHA.search(body):
                undone |= set(re.findall(r"#(\d+)", subject))
                reverted |= set(_REVERTED_SHA.findall(body))
                continue
            subject = subject.strip()
            added[sha] = (datetime.fromisoformat(date), {a or b for a, b in _MERGED_PR.findall(subject)})
            if (words := _PR_WORDS.match(subject)) and added[sha][1]:
                titles.setdefault(_slug(words.group(1) or words.group(2)), set()).update(added[sha][1])
        for sha in reverted & added.keys():
            undone |= added.pop(sha)[1]
        # Each PR and SHA keeps the date of the newest commit that landed it.
        self.prs: dict[str, datetime] = {}
        self._dates: dict[str, datetime] = {}
        for sha, (landed, prs) in sorted(added.items(), key=lambda item: item[1][0]):
            if prs & undone:
                continue
            self._dates[sha] = landed
            self.prs |= dict.fromkeys(prs - undone, landed)
        self._shas = sorted(self._dates)
        self._titles = {slug: prs - undone for slug, prs in titles.items()}

    def titled(self, slug: str, since: datetime) -> set[str]:
        """Return the PRs merged here on or after since whose title or branch reads as slug."""
        return {number for number in self._titles.get(slug, ()) if self.merged(number, since)}

    def merged(self, number: str, since: datetime) -> bool:
        """Return True if PR number merged here on or after since."""
        return number in self.prs and self.prs[number] >= since

    def has_commit(self, sha: str, since: datetime) -> bool:
        """Return True if exactly one commit on the branch starts with sha, and it landed on or after since."""
        index = bisect.bisect_left(self._shas, sha)
        # Sorted, so every SHA with this prefix sits from index on: one match means it is unique.
        matches = [full for full in self._shas[index : index + 2] if full.startswith(sha)]
        return len(matches) == 1 and self._dates[matches[0]] >= since


def _own_work(text: str) -> set[_Pull | str]:
    """Return the PR URLs and commits a task's text names as its own.

    A PR URL after a reference word in its sentence is skipped.
    """
    work: set[_Pull | str] = {
        _Pull(match.group(3), f"{match.group(1)}/{match.group(2)}".lower())
        for match in _TASK_PULL.finditer(text)
        if is_own(text, match.start())
    }
    return work | {sha.lower() for sha in _TASK_COMMIT.findall(text)}


class _Repos:
    """The default branch histories of local repos, read once per git directory and branch tip."""

    def __init__(self) -> None:
        self._reader = GitReader(_GIT_TIMEOUT_SECONDS)
        self._deadline = time.monotonic() + _GIT_BUDGET_SECONDS
        self._by_path: dict[str, tuple[str, _History] | None] = {}
        self._by_tip: dict[tuple[str, str, datetime], _History] = {}

    def _git(self, directory: Path, *args: str) -> str:
        return self._reader(directory, *args) if time.monotonic() < self._deadline else ""

    def _default_branch(self, directory: Path) -> str | None:
        for ref in _REMOTE_DEFAULTS:
            if name := self._git(directory, "rev-parse", "--verify", "-q", "--abbrev-ref", ref).strip():
                return name
        current = self._git(directory, "symbolic-ref", "-q", "--short", "HEAD").strip()
        return current if current in _LOCAL_DEFAULTS else None

    def origin(self, directory: Path) -> str | None:
        """Return the host/owner/repo of a repo's origin, or None."""
        match = _ORIGIN.search(self._git(directory, "remote", "get-url", "origin").strip())
        return f"{match.group(1)}/{match.group(2)}".lower() if match else None

    def read(self, path: str, since: datetime) -> tuple[str, _History] | None:
        """Return the git directory and default branch history since since of the repo holding path, or None."""
        if path in self._by_path:
            return self._by_path[path]
        given = Path(path).expanduser()
        directory = given if given.is_dir() else given.parent if given.is_file() or given.suffix else None
        found = None
        if directory and directory.is_dir() and (ref := self._default_branch(directory)):
            common = self._git(directory, "rev-parse", "--path-format=absolute", "--git-common-dir").strip()
            tip = self._git(directory, "rev-parse", "--verify", "-q", f"{ref}^{{commit}}").strip()
            if common and tip:
                if (common, tip, since) not in self._by_tip:
                    log = self._git(
                        directory, "log", "--format=%H%x00%cI%x00%s%x00%b%x1e", f"--since={since.isoformat()}", tip
                    )
                    self._by_tip[common, tip, since] = _History(log, self.origin(directory), ref)
                found = (common, self._by_tip[common, tip, since])
        self._by_path[path] = found
        return found


def _slug(text: str) -> str:
    """Return text as lowercase words joined by hyphens."""
    return "-".join(re.findall(r"[a-z0-9]+", text.lower()))


def _evidence(
    name: str,
    work: _Pull | str | None,
    issue: str | None,
    histories: list[_History],
    created: datetime,
    *,
    issues: IssueStates,
) -> str | None:
    """Return why the task is done since it was created, or None.

    By its own work on one of these repos, else its issue closed as completed, else the one PR
    merged on them whose title or branch reads as its name.
    """
    if issue:
        return f"issue {issue} closed as completed" if issues(issue) == "completed" else None
    if work is None:
        slug = name.removeprefix("task/")
        titled = [(h.ref, n) for h in histories for n in h.titled(slug, created - _PR_SLACK)]
        return f"PR #{titled[0][1]} title matches, merged on {titled[0][0]}" if len(titled) == 1 else None
    if isinstance(work, str):
        return next((f"commit {work} on {h.ref}" for h in histories if h.has_commit(work, created)), None)
    named = [history for history in histories if history.origin == work.origin]
    if len(named) != 1 or not named[0].merged(work.number, created - _PR_SLACK):
        return None
    return f"PR #{work.number} merged on {named[0].ref}"


def _created(created: str | None) -> datetime | None:
    """Return when a task was created as a UTC-aware time, or None for a missing or bad date."""
    try:
        start = datetime.fromisoformat(cast("str", created))
    except (TypeError, ValueError):
        return None
    return start if start.tzinfo else start.replace(tzinfo=UTC)


def resolve_done_tasks(db: Storage, project: str | None = None, issues: IssueStates | None = None) -> list[str]:
    """Resolve planned and in-progress tasks that local git shows done, returning one audit line each.

    Limited to one project when given. A task's one `commit <sha>` must be on the default branch
    of the repo holding its location, else of a repo registered to its project. Its one PR URL
    must have merged on the default branch of the one such repo whose origin host, owner and repo
    it names. The commit must land no earlier than the task was created, the PR no earlier than a
    day before. A task naming more than one PR or commit is skipped. A task naming none is resolved
    when the one GitHub issue it names closed as completed (read with gh, through issues when given),
    else when exactly one PR merged on those repos since a day before it was created has a title or
    branch that reads as its name. A task with no valid creation date is skipped.
    """
    registered: dict[str, list[str]] = {}
    for owner, path in db.projects.paths(project):
        registered.setdefault(owner, []).append(path)
    tasks: list[tuple[str, str, list[str], datetime, _Pull | str | None, str | None]] = []
    for owner, name, location, created_at, text in db.maintenance.open_tasks(project):
        if (created := _created(created_at)) is None or len(work := _own_work(text)) > 1:
            continue
        issue = None if work else task_issue(text)
        paths = [] if issue else [location] if location else registered.get(owner, [])
        tasks.append((owner, name, paths, created, next(iter(work), None), issue))
    oldest: dict[str, datetime] = {}
    for _, _, paths, created, _, _ in tasks:
        for path in paths:
            oldest[path] = min(oldest.get(path, created), created)
    repos, issues = _Repos(), IssueStates() if issues is None else issues
    lines: list[str] = []
    for owner, name, paths, created, own, issue in tasks:
        found = [repo for path in paths if (repo := repos.read(path, oldest[path] - _PR_SLACK))]
        if (evidence := _evidence(name, own, issue, list(dict(found).values()), created, issues=issues)) is None:
            continue
        try:
            db.entities.set_status(owner, name, "resolved")
        except ValueError:
            logger.warning("skipped resolving %s/%s", owner, name, exc_info=True)
            continue
        lines.append(f"[{owner}/{name}] - resolved: {evidence} (auto)")
    return lines
