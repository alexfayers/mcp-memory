"""Read the state of the one GitHub issue a task names, with the gh CLI, failing soft."""

from __future__ import annotations

import re
import shutil
import subprocess
import time

# Words earlier in a sentence that make a PR or issue in it other work, not the task's own.
_REFERENCE = re.compile(
    r"\b(?:depends? on|blocked by|after|see|upstream|waits? (?:on|for)|based on|stacked on|related to|follow-?up to)\b",
    re.IGNORECASE,
)
_SENTENCE_END = re.compile(r"[.!?](?:\s|$)|\n")
# A task names an issue as its URL or as owner/repo#N.
_TASK_ISSUE = re.compile(r"https://github\.com/([\w.-]+/[\w.-]+)/issues/(\d+)\b|(?<![\w/.-])([\w.-]+/[\w.-]+)#(\d+)\b")
# One gh call must never stall a dream, and all calls of one pass stop after the budget.
_GH_TIMEOUT_SECONDS = 10
_GH_BUDGET_SECONDS = 30


def is_own(text: str, start: int) -> bool:
    """Return True unless a reference word comes earlier in the sentence holding text[start]."""
    return not _REFERENCE.search(_SENTENCE_END.split(text[:start])[-1])


def task_issue(text: str) -> str | None:
    """Return the one issue a task's text names as its own, as owner/repo#N, or None when it names none or several.

    An issue after a reference word in its sentence is skipped.
    """
    issues = {
        f"{(match.group(1) or match.group(3)).lower()}#{match.group(2) or match.group(4)}"
        for match in _TASK_ISSUE.finditer(text)
        if is_own(text, match.start())
    }
    return issues.pop() if len(issues) == 1 else None


def _gh(*args: str) -> str:
    """Run gh with one timeout, returning stdout, or "" when gh is missing or fails."""
    if (gh := shutil.which("gh")) is None:
        return ""
    try:
        run = subprocess.run(
            [gh, *args],
            check=False,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=_GH_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return run.stdout if run.returncode == 0 else ""


class IssueStates:
    """Issue states read once each: "open", the state_reason of a closed issue such as "completed", else "closed".

    The gh budget starts at the first read.
    """

    def __init__(self) -> None:
        self._deadline: float | None = None
        self._states: dict[str, str | None] = {}

    def __call__(self, issue: str) -> str | None:
        """Return the state of owner/repo#N, or None when it cannot be read."""
        if issue not in self._states:
            repo, number = issue.split("#")
            if self._deadline is None:
                self._deadline = time.monotonic() + _GH_BUDGET_SECONDS
            out = (
                _gh("api", f"repos/{repo}/issues/{number}", "--jq", '.state + " " + (.state_reason // "")')
                if time.monotonic() < self._deadline
                else ""
            )
            state, _, reason = out.strip().partition(" ")
            self._states[issue] = "open" if state == "open" else (reason or "closed") if state == "closed" else None
        return self._states[issue]
