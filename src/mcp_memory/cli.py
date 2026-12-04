"""CLI entry point for mcp-memory."""

from __future__ import annotations

import argparse
from collections import Counter
import contextlib
from dataclasses import dataclass, replace
import functools
import getpass
from http import HTTPStatus
import http.client
from importlib.metadata import version
import itertools
import json
import os
from pathlib import Path
import platform
import pwd
import re
import shlex
import shutil
import signal
import sqlite3
import subprocess
import sys
import textwrap
import time
from typing import TYPE_CHECKING, Any, cast
import urllib.error
import urllib.request

from cline_hooks.core.user_install import resolve_user_binary, user_path

from . import api_client
from .backup import backup_database, restore_backup
from .config import (
    _DEFAULT_PORT,
    _LAUNCHD_LABEL,
    _LAUNCHD_PLIST,
    _SYSTEMD_UNIT,
    LOG_NAME,
    adopt_env_settings,
    api_base,
    get_backup_dir,
    get_backup_enabled,
    get_config_path,
    get_db_path,
    get_default_db_path,
    get_memory_url,
    get_no_service,
    get_old_default_db_path,
    get_pi_agent_dir,
    get_state_dir,
    get_surfaced_retention_days,
    is_server_reachable,
    load_settings,
    resolve_port,
    settings_export,
)
from .jsonc import read_config, write_config
from .path_migration import migrate
from .relocate import SIDECAR_SUFFIXES, parse_db_path_from_plist, parse_db_path_from_systemd, relocate_db

if TYPE_CHECKING:
    from collections.abc import Callable

_DREAM_API_TIMEOUT_SECONDS = 10
_DREAM_POLL_SECONDS = 1
_CLEAR_LINE = "\r\x1b[K"
_TERMINAL_ESCAPE = re.compile(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b\[[0-?]*[ -/]*[@-~]")
_CONTROL_CHARACTER = re.compile(r"[\x00-\x1f\x7f]")
_PORT_PROBE_TIMEOUT_SECONDS = 2
_FLUSH_TIMEOUT_SECONDS = 10
_SYSTEMD_RESTART_TIMEOUT_SECONDS = 200
_TIMEOUT_EXIT_CODE = 124

__all__ = ["Path", "argparse", "subprocess"]

_LEGACY_AGENT_LABEL = "com.memory-agent"
_LEGACY_AGENT_PLIST = Path.home() / "Library" / "LaunchAgents" / f"{_LEGACY_AGENT_LABEL}.plist"
_LEGACY_AGENT_UNIT = Path("/etc/systemd/system/memory-agent.service")
_LEGACY_AGENT_SERVERS = ("memory-agent", "memory_agent")
_OWN_SERVER_URL_RE = re.compile(r"http://(?:localhost|127\.0\.0\.1):\d+/mcp(?![\w/.-])")
_TELEMETRY_OPT_OUT_ENV = ("DO_NOT_TRACK", "LLM_PROMPTS_NO_TELEMETRY")
_INSTALLED_ENV_NAME_RE = re.compile("|".join([r"MCP_\w+", *_TELEMETRY_OPT_OUT_ENV]))
_PLIST_ENV_RE = re.compile(r"<key>(\w+)</key>\s*<string>([^<]*)</string>")
_SYSTEMD_ENV_LINE_RE = re.compile(r"^[ \t]*Environment[ \t]*=(.*)$", re.MULTILINE)
_SYSTEMD_CONTINUATION_RE = re.compile(r"\\\n(?:[ \t]*[#;].*\n)*")


@dataclass(frozen=True)
class _ServiceSpec:
    """Everything that differs between the two servers when installing a service."""

    name: str
    binary_name: str
    label: str
    description: str
    port: str
    env: dict[str, str]
    log_path: Path
    plist_path: Path
    systemd_unit: Path


def _memory_spec(port: str, db_path: Path) -> _ServiceSpec:
    """Service spec for the mcp-memory data server."""
    env = {"MCP_MEMORY_DB_PATH": str(db_path), "MCP_MEMORY_PORT": port}
    env.update({k: v for k, v in os.environ.items() if k in _TELEMETRY_OPT_OUT_ENV})
    path = user_path()
    if path:
        env["PATH"] = path
    return _ServiceSpec(
        name="memory",
        binary_name="mcp-memory",
        label=_LAUNCHD_LABEL,
        description="mcp-memory server",
        port=port,
        env=env,
        log_path=get_state_dir() / LOG_NAME,
        plist_path=_LAUNCHD_PLIST,
        systemd_unit=_SYSTEMD_UNIT,
    )


def _find_binary(name: str) -> str:
    """Find a console-script binary of the user-wide install, or exit with an error."""
    path = resolve_user_binary(name)
    if not path:
        print(f"Error: {name} not found in PATH outside virtual environments", file=sys.stderr)
        sys.exit(1)
    return str(path)


def _plist_env_entries(env: dict[str, str]) -> str:
    """Render env vars as launchd plist EnvironmentVariables entries."""
    return "\n".join(
        f"                <key>{key}</key>\n                <string>{value}</string>" for key, value in env.items()
    )


def _systemd_env_lines(env: dict[str, str]) -> str:
    """Render env vars as systemd Environment= lines."""
    return "\n".join(f"Environment={key}={value}" for key, value in env.items())


def _render_plist(spec: _ServiceSpec, *, binary: str) -> str:
    """Render a macOS launchd plist for a service spec."""
    env_entries = _plist_env_entries(spec.env)
    return textwrap.dedent(f"""\
        <?xml version="1.0" encoding="UTF-8"?>
        <!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" \
"http://www.apple.com/DTDs/PropertyList-1.0.dtd">
        <plist version="1.0">
        <dict>
            <key>Label</key>
            <string>{spec.label}</string>
            <key>ProgramArguments</key>
            <array>
                <string>{binary}</string>
            </array>
            <key>EnvironmentVariables</key>
            <dict>
{env_entries}
            </dict>
            <key>RunAtLoad</key>
            <true/>
            <key>KeepAlive</key>
            <true/>
            <key>StandardOutPath</key>
            <string>{spec.log_path}</string>
            <key>StandardErrorPath</key>
            <string>{spec.log_path}</string>
        </dict>
        </plist>
    """)


def _render_systemd(spec: _ServiceSpec, *, binary: str, user: str) -> str:
    """Render a systemd unit for a service spec."""
    env_lines = _systemd_env_lines(spec.env)
    return (
        "[Unit]\n"
        f"Description={spec.description}\n"
        "After=network.target\n\n"
        "[Service]\n"
        f"ExecStart={binary}\n"
        f"{env_lines}\n"
        f"User={user}\n"
        "Restart=always\n"
        "RestartSec=3\n"
        f"StandardOutput=append:{spec.log_path}\n"
        f"StandardError=append:{spec.log_path}\n\n"
        "[Install]\n"
        "WantedBy=multi-user.target\n"
    )


def _loaded_launchd_plist(uid: int, label: str) -> str | None:
    """Return the plist path launchd loaded a label from, or None if it is not loaded."""
    result = subprocess.run(["launchctl", "print", f"gui/{uid}/{label}"], capture_output=True, text=True, check=False)
    if result.returncode != 0:
        return None
    match = re.search(r"^\s*path = (.+)$", result.stdout, re.MULTILINE)
    return match.group(1).strip() if match else None


def _reload_launchd(plist_path: Path, label: str) -> None:
    """Reload a launchd job from its plist and start it."""
    uid = os.getuid()
    subprocess.run(["launchctl", "bootout", f"gui/{uid}", str(plist_path)], capture_output=True, check=False)
    subprocess.run(["launchctl", "bootstrap", f"gui/{uid}", str(plist_path)], check=True)
    subprocess.run(["launchctl", "kickstart", f"gui/{uid}/{label}"], check=True)


def _setup_launchd(spec: _ServiceSpec, binary: str) -> None:
    """Generate and install a macOS launchd plist from a service spec.

    Refuses when the label is already loaded from a different plist: launchd labels
    are per user, so a plist under another HOME would replace that HOME's service.
    """
    uid = os.getuid()
    loaded = _loaded_launchd_plist(uid, spec.label)
    if loaded and loaded != str(spec.plist_path):
        print(
            f"Error: {spec.label} is already loaded from {loaded}; "
            f"run `launchctl bootout gui/{uid}/{spec.label}` first to replace it",
            file=sys.stderr,
        )
        sys.exit(1)

    spec.plist_path.parent.mkdir(parents=True, exist_ok=True)
    spec.log_path.parent.mkdir(parents=True, exist_ok=True)
    spec.plist_path.write_text(_render_plist(spec, binary=binary))
    _reload_launchd(spec.plist_path, spec.label)
    print(f"Installed launchd service: {spec.plist_path}")
    print(f"  Logs: {spec.log_path}")


def _setup_systemd(spec: _ServiceSpec, binary: str) -> None:
    """Generate and install a system-wide systemd unit from a service spec.

    Refuses to replace an existing unit while HOME differs from the user's real home,
    since the unit path is fixed and the new unit would point at the redirected HOME.
    """
    real_home = Path(pwd.getpwuid(os.getuid()).pw_dir)
    if spec.systemd_unit.exists() and Path.home() != real_home:
        print(
            f"Error: {spec.systemd_unit} already exists and HOME is {Path.home()}, not {real_home}; "
            "run with the real HOME to replace it",
            file=sys.stderr,
        )
        sys.exit(1)

    spec.log_path.parent.mkdir(parents=True, exist_ok=True)
    unit_content = _render_systemd(spec, binary=binary, user=getpass.getuser())

    subprocess.run(
        ["sudo", "tee", str(spec.systemd_unit)],
        input=unit_content.encode(),
        capture_output=True,
        check=True,
    )
    subprocess.run(["sudo", "systemctl", "daemon-reload"], check=True)
    subprocess.run(["sudo", "systemctl", "enable", "--now", spec.systemd_unit.name], check=True)
    print(f"Installed systemd service: {spec.systemd_unit}")
    print(f"  Logs: {spec.log_path}")
    print(f"  Status: sudo systemctl status {spec.name}")


def _setup_service_from_spec(spec: _ServiceSpec) -> None:
    """Install a service for the given spec on the current platform."""
    binary = _find_binary(spec.binary_name)
    system = platform.system()
    if system == "Darwin":
        _setup_launchd(spec, binary)
    elif system == "Linux":
        _setup_systemd(spec, binary)
    else:
        print(f"Unsupported platform: {system}", file=sys.stderr)
        sys.exit(1)
    print(f"Server running on http://localhost:{spec.port}/mcp")


def _parse_plist_kept_env(content: str) -> dict[str, str]:
    """Return the MCP_* and telemetry opt-out env set in a launchd plist."""
    return {k: v for k, v in _PLIST_ENV_RE.findall(content) if _INSTALLED_ENV_NAME_RE.fullmatch(k)}


def _split_assignments(line: str) -> list[str]:
    """Split an Environment= value into assignments, or none when its quotes are unbalanced."""
    try:
        return shlex.split(line)
    except ValueError:
        return []


def _parse_systemd_kept_env(content: str) -> dict[str, str]:
    """Return the MCP_* and telemetry opt-out env set in a systemd unit, across quoted, multi and continued lines."""
    assignments = (
        assignment
        for line in _SYSTEMD_ENV_LINE_RE.findall(_SYSTEMD_CONTINUATION_RE.sub(" ", content))
        for assignment in _split_assignments(line)
    )
    pairs = (assignment.partition("=") for assignment in assignments)
    return {key: value for key, _, value in pairs if _INSTALLED_ENV_NAME_RE.fullmatch(key)}


def _kept_env_files(system: str) -> tuple[Path, Path, Callable[[str], dict[str, str]]] | None:
    """Return the retired-agent file, the mcp-memory service file and the kept-env parser for a platform."""
    if system == "Darwin":
        return _LEGACY_AGENT_PLIST, _LAUNCHD_PLIST, _parse_plist_kept_env
    if system == "Linux":
        return _LEGACY_AGENT_UNIT, _SYSTEMD_UNIT, _parse_systemd_kept_env
    return None


def _read_kept_env(path: Path, parse: Callable[[str], dict[str, str]]) -> dict[str, str]:
    """Read the MCP_* and telemetry opt-out env from a service file, or {} when it is absent."""
    return parse(path.read_text(encoding="utf-8")) if path.exists() else {}


def _keep_installed_env(spec: _ServiceSpec) -> _ServiceSpec:
    """Keep the telemetry opt-out env already in the installed service unless the spec sets it."""
    files = _kept_env_files(platform.system())
    if not files:
        return spec
    env = dict(spec.env)
    for key, value in _read_kept_env(files[1], files[2]).items():
        if key in _TELEMETRY_OPT_OUT_ENV:
            env.setdefault(key, value)
    return replace(spec, env=env)


def _adopt_env_settings() -> None:
    """Move the settings that removed variables set, in the shell or a service file, to the config file.

    The shell wins over the installed service, which wins over the retired memory-agent service.
    A setting the config file already has is kept.
    """
    files = _kept_env_files(platform.system())
    legacy, installed = (_read_kept_env(files[0], files[2]), _read_kept_env(files[1], files[2])) if files else ({}, {})
    adopted = adopt_env_settings({**legacy, **installed, **os.environ})
    if adopted:
        print(f"Moved {', '.join(adopted)} to {get_config_path()}")


def _remove_legacy_agent_service() -> None:
    """Stop and delete the retired memory-agent service, if one is installed."""
    if get_no_service():
        return
    system = platform.system()
    if system == "Darwin" and _LEGACY_AGENT_PLIST.exists():
        subprocess.run(
            ["launchctl", "bootout", f"gui/{os.getuid()}", str(_LEGACY_AGENT_PLIST)],
            capture_output=True,
            check=False,
        )
        _LEGACY_AGENT_PLIST.unlink()
        print(f"Removed retired memory-agent launchd service: {_LEGACY_AGENT_PLIST}")
    elif system == "Linux" and _LEGACY_AGENT_UNIT.exists():
        subprocess.run(["sudo", "systemctl", "disable", "--now", _LEGACY_AGENT_UNIT.name], check=False)
        subprocess.run(["sudo", "rm", str(_LEGACY_AGENT_UNIT)], check=True)
        subprocess.run(["sudo", "systemctl", "daemon-reload"], check=True)
        print(f"Removed retired memory-agent systemd service: {_LEGACY_AGENT_UNIT}")


def _cmd_setup_service(args: argparse.Namespace) -> None:
    """Handle the setup-service subcommand."""
    _adopt_env_settings()
    if get_no_service():
        print(f"no_service is set in {get_config_path()}, so no background service was installed", file=sys.stderr)
        return
    _setup_service_from_spec(_keep_installed_env(_memory_spec(args.port, Path(args.db_path).expanduser())))
    _remove_legacy_agent_service()


def _detect_service_db_path() -> str | None:
    """Read the configured DB path from an installed service config, if any."""
    if _LAUNCHD_PLIST.exists():
        return parse_db_path_from_plist(_LAUNCHD_PLIST.read_text(encoding="utf-8"))
    if _SYSTEMD_UNIT.exists():
        return parse_db_path_from_systemd(_SYSTEMD_UNIT.read_text(encoding="utf-8"))
    return None


def _stop_service() -> bool:
    """Stop the running service if installed. Returns True if a service was found."""
    system = platform.system()
    if system == "Darwin" and _LAUNCHD_PLIST.exists():
        subprocess.run(
            ["launchctl", "bootout", f"gui/{os.getuid()}", str(_LAUNCHD_PLIST)],
            capture_output=True,
            check=False,
        )
        return True
    if system == "Linux" and _SYSTEMD_UNIT.exists():
        subprocess.run(["sudo", "systemctl", "stop", _SYSTEMD_UNIT.name], check=False)
        return True
    return False


def _remove_service() -> bool:
    """Stop the service and delete its plist or systemd unit. Returns True if a service was found."""
    if not _stop_service():
        return False
    if platform.system() == "Darwin":
        _LAUNCHD_PLIST.unlink()
        print(f"Removed launchd service: {_LAUNCHD_PLIST}")
    else:
        subprocess.run(["sudo", "systemctl", "disable", _SYSTEMD_UNIT.name], check=False)
        subprocess.run(["sudo", "rm", str(_SYSTEMD_UNIT)], check=True)
        subprocess.run(["sudo", "systemctl", "daemon-reload"], check=True)
        print(f"Removed systemd service: {_SYSTEMD_UNIT}")
    return True


def _cmd_restart() -> None:
    """Restart the running mcp-memory service, or report that none is installed."""
    system = platform.system()
    if system == "Darwin" and _LAUNCHD_PLIST.exists():
        returncode = subprocess.run(
            ["launchctl", "kickstart", "-k", f"gui/{os.getuid()}/{_LAUNCHD_LABEL}"],
            check=False,
        ).returncode
        hint = ""
    elif system == "Linux" and _SYSTEMD_UNIT.exists():
        command = ["systemctl", "restart", _SYSTEMD_UNIT.name]
        check_status = f"Check: systemctl status {_SYSTEMD_UNIT.name}"
        argv = command if os.geteuid() == 0 else ["sudo", "-n", *command]
        try:
            proc = subprocess.Popen(
                argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
            )
        except OSError as exc:
            print(f"Error: could not run {argv[0]}: {exc}", file=sys.stderr)
            sys.exit(1)
        try:
            output, _ = proc.communicate(timeout=_SYSTEMD_RESTART_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            print(
                f"Error: mcp-memory service restart timed out after {_SYSTEMD_RESTART_TIMEOUT_SECONDS}s "
                f"and may still be running. {check_status}",
                file=sys.stderr,
            )
            sys.exit(_TIMEOUT_EXIT_CODE)
        sys.stderr.write(output)
        returncode = proc.returncode
        hint = f" If sudo needs a password, run: {shlex.join(['sudo', *command])}. {check_status}"
    else:
        print("No mcp-memory service installed on this platform.")
        return

    if returncode != 0:
        print(f"Error: failed to restart mcp-memory service.{hint}", file=sys.stderr)
        sys.exit(returncode)
    print("Restarted mcp-memory service.")


def _dream_api(
    path: str, body: dict[str, object] | None = None, *, refused: str = "dream not started"
) -> dict[str, object]:
    """Call the running server's dream API and return its JSON, exiting non-zero on refusal or no server.

    A refusal prints ``refused`` and the server's reason. A server without the endpoint is reported as too old.
    """
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(  # ruff: ignore[suspicious-url-open-usage]
        f"{api_base()}/api/{path}",
        data=data,
        headers={"Content-Type": "application/json"},
        method="GET" if body is None else "POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=_DREAM_API_TIMEOUT_SECONDS) as response:  # ruff: ignore[suspicious-url-open-usage]
            payload: dict[str, object] = json.load(response)
    except urllib.error.HTTPError as error:
        if error.code == HTTPStatus.NOT_FOUND:
            print("Error: the running mcp-memory server is too old for this. Run mcp-memory restart.", file=sys.stderr)
            sys.exit(1)
        try:
            reason = json.load(error).get("reason", error.reason)
        except (ValueError, AttributeError, OSError, http.client.HTTPException):
            reason = error.reason
        print(f"Error: {refused}: {reason}", file=sys.stderr)
        sys.exit(1)
    except (urllib.error.URLError, OSError):
        print("Error: mcp-memory server is not running.", file=sys.stderr)
        sys.exit(1)
    return payload


def _plain(text: str) -> str:
    """Strip terminal escapes and control characters from one line of server text."""
    return _CONTROL_CHARACTER.sub("", _TERMINAL_ESCAPE.sub("", text))


def _status_line(state: dict[str, object], elapsed: float) -> str:
    """Return a running pass's live status, e.g. "turn 3, 42s: search_nodes q", cut to the terminal width."""
    progress = state.get("progress")
    progress = progress if isinstance(progress, dict) else {}
    line = f"turn {progress.get('turns', 0)}, {round(elapsed)}s"
    if current := _plain(str(progress.get("current", ""))):
        line = f"{line}: {current}"
    return line[: shutil.get_terminal_size().columns - 1]


def _thousands(tokens: int) -> str:
    """Format a token count in thousands from 1000 up, e.g. 123k."""
    return f"{round(tokens / 1000)}k" if tokens >= 1000 else str(tokens)


def _pass_summary(last_pass: object) -> str:
    """Return a one-line usage summary of a finished pass, or "" when it reported no usage."""
    metrics = last_pass.get("metrics") if isinstance(last_pass, dict) else None
    if not metrics or metrics.get("input_tokens") is None:
        return ""
    parts = [
        f"{_thousands(metrics['input_tokens'])} in",
        f"{_thousands(metrics.get('output_tokens') or 0)} out",
        f"{_thousands(metrics.get('cache_read_tokens') or 0)} cache read",
    ]
    cost = metrics.get("cost_usd")
    tail = [f"{metrics.get('num_turns') or 0} turns"]
    if cost is not None:
        tail.append(f"${cost:.2f}")
    if metrics.get("duration_ms") is not None:
        tail.append(f"{round(metrics['duration_ms'] / 1000)}s")
    return f"tokens: {' / '.join(parts)}, {', '.join(tail)}"


def _action_counts(last_pass: object) -> str:
    """Return a finished pass's operation count per action, e.g. "merge 2, rename 1", or "" when it had none."""
    operations = last_pass.get("operations") if isinstance(last_pass, dict) else None
    counts = Counter(operation["action"] for operation in operations or [])
    return ", ".join(f"{action} {count}" for action, count in counts.items())


def _follow_pass(*, live: bool) -> dict[str, object]:
    """Poll the running pass until it finishes, printing each new line of its agent session, and return its final state.

    On a terminal, a live status line is redrawn in place below the session lines.
    """
    started = time.monotonic() if live else 0.0
    printed = 0
    while True:
        state = _dream_api(f"dream?session={printed}")
        session = cast("list[str]", state.get("session") or [])
        if live:
            print(_CLEAR_LINE, end="")
        for entry in session:
            for line in entry.splitlines():
                print(_plain(line), flush=True)
        printed += len(session)
        if not state["running"]:
            return state
        if live:
            print(_status_line(state, time.monotonic() - started), end="", flush=True)
        time.sleep(_DREAM_POLL_SECONDS)


def _cmd_dream(args: argparse.Namespace) -> None:
    """Run a dream pass and follow it until it ends, unless detached.

    A heavy dream on a terminal runs as an interactive agent session with the user. Every other pass runs on the
    server.
    """
    if args.tier == "heavy" and not args.detach and sys.stdin.isatty() and sys.stdout.isatty():
        _run_interactive_heavy_dream()
        return
    _dream_api("dream/trigger", {"tier": args.tier})
    print(f"Started {args.tier} dream pass.")
    if args.detach:
        return
    live = sys.stdout.isatty()
    try:
        state = _follow_pass(live=live)
    except KeyboardInterrupt:
        if live:
            print(_CLEAR_LINE, end="", flush=True)
        print("Stopped following. The dream pass keeps running on the server.", file=sys.stderr)
        sys.exit(130)
    print(json.dumps(state["last_pass"], indent=2))
    counts = _action_counts(state["last_pass"])
    if counts:
        print(f"actions: {counts}")
    summary = _pass_summary(state["last_pass"])
    if summary:
        print(summary)
    if isinstance(state["last_pass"], dict) and state["last_pass"].get("ok") is False:
        sys.exit(1)


def _run_interactive_heavy_dream() -> None:
    """Hold the server's dream slot, back up the database when backups are on, then run an interactive heavy dream.

    Ctrl-C goes to the agent session only: a caught signal resets to its default in the child process.
    """
    from .dream import interactive_heavy_dream_command

    command = interactive_heavy_dream_command()
    if command is None:
        print("Error: an interactive heavy dream needs pi or claude on PATH.", file=sys.stderr)
        sys.exit(1)
    # shortcut: the slot is tied to this CLI's PID, not the agent's, so a CLI killed with SIGKILL frees the
    # slot while its agent may still run. Upgrade when the server can watch the agent process itself.
    token = _dream_api("dream/claim", {"pid": os.getpid()}).get("token")
    try:
        if get_backup_enabled():
            try:
                backup_database()
            except (OSError, sqlite3.Error) as error:
                print(f"Error: database backup failed: {error}", file=sys.stderr)
                sys.exit(1)
        previous = signal.signal(signal.SIGINT, lambda *_: None)
        try:
            returncode = subprocess.run(command, check=False).returncode
        finally:
            signal.signal(signal.SIGINT, previous)
    finally:
        with contextlib.suppress(SystemExit):
            _dream_api("dream/release", {"token": token}, refused="dream slot not released")
    if returncode:
        sys.exit(returncode)


def _cmd_telemetry_flush(_args: argparse.Namespace) -> None:
    """Ask the running server to send its pending usage telemetry. Silent when it is not running."""
    request = urllib.request.Request(  # ruff: ignore[suspicious-url-open-usage]
        f"{api_base()}/api/telemetry/flush", method="POST"
    )
    try:
        urllib.request.urlopen(request, timeout=_FLUSH_TIMEOUT_SECONDS).close()  # ruff: ignore[suspicious-url-open-usage]
    except (urllib.error.URLError, OSError):
        return


def _copy_old_default_folder(source: Path, target: Path) -> None:
    """Copy the files next to a database at the old default path into the target's folder, once.

    The database and its sidecars are left for `relocate_db`, and the old files stay in place.

    Raises:
        OSError: The folder could not be copied.
    """
    old = get_old_default_db_path().resolve()
    if source != old or not old.parent.is_dir():
        return
    database = {old.name, *(f"{old.name}{suffix}" for suffix in SIDECAR_SUFFIXES)}
    children = sorted(child for child in old.parent.iterdir() if child.name not in database)
    copies = [(child, target.parent / child.name) for child in children]
    failures = migrate({"data": target.parent}, copies)
    if failures:
        raise OSError("; ".join(failures.values()))


def _cmd_migrate_db(args: argparse.Namespace) -> None:
    """Move the database to the default location and repoint the service at it."""
    target = get_default_db_path()
    source = Path(args.source).expanduser() if args.source else None
    if source is None:
        detected = _detect_service_db_path()
        if detected:
            source = Path(detected).expanduser()
        elif load_settings().db_path:
            print(f"MCP_MEMORY_DB_PATH or db_path is set, so its database stays at {get_db_path()}")
            return
        else:
            source = get_db_path()

    source = source.resolve()
    if source == target.resolve():
        print(f"Database already at the default location: {target}")
        return
    if not source.exists():
        print(f"Error: source database not found: {source}", file=sys.stderr)
        sys.exit(1)

    had_service = _stop_service()
    if not had_service and _server_is_running():
        print("Error: an mcp-memory server is running; stop it, then run migrate-db again", file=sys.stderr)
        sys.exit(1)
    try:
        _copy_old_default_folder(source, target)
        moved = relocate_db(source, target)
    except (ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        if had_service:
            _cmd_setup_service(argparse.Namespace(port=resolve_port(), db_path=str(source)))
        sys.exit(1)
    print(f"Moved {moved} entities: {source} -> {target}")

    if had_service:
        port = resolve_port()
        _cmd_setup_service(argparse.Namespace(port=port, db_path=str(target)))
        print("Service repointed at the default database location.")
    else:
        print("No installed service found; start the server to use the migrated database.")


def _server_is_running() -> bool:
    """Return whether something is listening on the configured server URL."""
    return is_server_reachable(_PORT_PROBE_TIMEOUT_SECONDS)


def _cmd_restore(args: argparse.Namespace) -> None:
    """Replace the local database with a backup, keeping a copy of the replaced database."""
    backup_file = Path(args.backup_file).expanduser()
    if not backup_file.is_file():
        print(f"Error: backup file not found: {backup_file}", file=sys.stderr)
        sys.exit(1)
    if _server_is_running():
        print("Error: the mcp-memory server is running. Stop it before restoring.", file=sys.stderr)
        sys.exit(1)
    try:
        previous = restore_backup(backup_file, get_db_path(), get_backup_dir())
    except sqlite3.DatabaseError as exc:
        print(f"Error: {backup_file} is not a valid database backup: {exc}", file=sys.stderr)
        sys.exit(1)
    except OSError as exc:
        print(f"Error: restore failed: {exc}", file=sys.stderr)
        sys.exit(1)
    print(f"Restored {get_db_path()} from {backup_file}")
    if previous:
        print(f"Previous database saved to {previous}")


def _api(op: str, args: dict[str, Any]) -> Any:
    """Run a server operation, exiting with its error when the server cannot be reached or refuses."""
    try:
        return api_client.call(op, args)
    except api_client.ApiError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


def _cmd_audit(args: argparse.Namespace) -> None:
    """Emit the structural-hygiene report or proposed fix plan as JSON, optionally applying the safe steps first."""
    project = None if args.all_projects else args.project
    print(json.dumps(_api("audit", {"project": project, "plan": args.propose_plan, "apply": args.apply}), indent=2))


def _cmd_eval(args: argparse.Namespace) -> None:
    """Report search-ranking quality over recorded retrieval telemetry (read-only)."""
    from .eval import EvalReport

    report = EvalReport(
        **_api("eval", {"k": args.k, "since": args.since, "min_content_tokens": args.min_content_tokens})
    )
    window = f", since {args.since}" if args.since else ""
    if args.min_content_tokens:
        window += f", min_content_tokens={args.min_content_tokens}"
    print(f"Ranking quality over {report.query_count} labelled queries (k={report.k}{window}):")
    print(f"  mean precision@{report.k}: {report.mean_precision_at_k:.3f}")
    print(
        f"    fraction of top-{report.k} results that were relevant; best case up to 1.0 "
        f"({1 / report.k:.3g} if only 1 relevant item), worst case 0.0"
    )
    print(f"  MRR: {report.mrr:.3f}")
    mrr_bounds = "best case 1.0, worst case 0.0"
    print(
        f"    1/rank of the first relevant result; {mrr_bounds}; "
        f"{report.mrr:.3f} means it sits around rank {1 / report.mrr:.1f}"
        if report.mrr
        else f"    1/rank of the first relevant result; {mrr_bounds}"
    )
    print(f"  mean recall@{report.k}: {report.mean_recall_at_k:.3f}")
    print(f"    fraction of all relevant items that made it into the top {report.k}; best case 1.0, worst case 0.0")
    print(f"  mean nDCG@{report.k}: {report.mean_ndcg_at_k:.3f}")
    print(
        "    ranking quality vs. the ideal order, normalised to the true relevant-set size; "
        "best case 1.0, worst case 0.0; not capped by small relevant sets like precision is"
    )
    print(f"  mean success@{report.k}: {report.mean_success_at_k:.3f}")
    print(
        f"    whether any relevant item made it into the top {report.k}; best case 1.0, "
        "worst case 0.0; not subject to the precision@k ceiling that a single-relevant-item "
        "query imposes on precision@k"
    )


def _cmd_metrics(args: argparse.Namespace) -> None:
    """Emit per-tool usage metrics (byte-size proxies + option frequencies) as JSON on stdout."""
    print(json.dumps(_api("metrics", {"since": args.since}), indent=2))


def _cmd_export(args: argparse.Namespace) -> None:
    """Export the entire memory database to a JSON file."""
    output_path = Path(args.output_path).expanduser()
    output_path.write_text(json.dumps(_api("export", {}), indent=2), encoding="utf-8")
    print(f"Exported database to {output_path}")


def _cmd_import(args: argparse.Namespace) -> None:
    """Merge selected projects from a JSON export into the server's database."""
    from .export_import import ImportSummary, list_export_projects, load_export

    try:
        data = load_export(Path(args.input_path).expanduser())
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    if not args.project:
        print("Projects available in export file:")
        for name in list_export_projects(data):
            print(f"  {name}")
        print("Re-run with --project name1,name2 to import (nothing was imported).")
        return

    names = [name.strip() for name in args.project.split(",") if name.strip()]
    summary = ImportSummary(**_api("import", {"data": data, "projects": names, "dry_run": args.dry_run}))
    print(summary.render())


def _is_own_entry(entry: object) -> bool:
    """Return whether an MCP config entry points at an mcp-memory server, as install writes it."""
    return isinstance(entry, dict) and any(
        isinstance(entry.get(key), str) and bool(_OWN_SERVER_URL_RE.fullmatch(entry[key]))
        for key in ("url", "serverUrl")
    )


def _any_entry(_entry: object) -> bool:
    return True


_CONFIG_ERRORS = (OSError, TypeError, ValueError)


def _remove_mcp_servers(
    mcp_path: Path,
    servers_path: tuple[str, ...],
    names: tuple[str, ...] = _LEGACY_AGENT_SERVERS,
    owned: Callable[[object], bool] = _any_entry,
) -> bool:
    """Delete the named entries that `owned` accepts under `servers_path` in an MCP config, leaving all else intact."""
    config = read_config(mcp_path)
    servers: object = config
    for key in servers_path:
        servers = servers.get(key) if isinstance(servers, dict) else None
    if not isinstance(servers, dict):
        return False
    stale = [name for name in names if name in servers and owned(servers[name])]
    for name in stale:
        del servers[name]
    if stale:
        write_config(mcp_path, config)
        print(f"Removed {', '.join(stale)} MCP server from {mcp_path}.")
    return bool(stale)


def _strip_kiro_servers(
    agent: dict[str, Any], names: tuple[str, ...], owned: Callable[[object], bool] = _any_entry
) -> list[str]:
    """Delete the named servers and their tool entries from a Kiro agent config, returning what was removed.

    A server whose entry `owned` rejects keeps its entry and tool entries.
    """
    servers = agent.get("mcpServers", {})
    names = tuple(name for name in names if name not in servers or owned(servers[name]))
    removed = [name for name in names if name in servers]
    for name in removed:
        del agent["mcpServers"][name]
    stale_tools = {f"@{name}" for name in names}
    for key in ("allowedTools", "tools"):
        if stale_tools & set(agent.get(key, [])):
            agent[key] = [tool for tool in agent[key] if tool not in stale_tools]
            removed.append(key)
    return removed


def _remove_kiro_servers(agent_path: Path) -> bool:
    """Remove the memory server from a Kiro agent config. Returns True if it was found."""
    agent = read_config(agent_path)
    removed = _strip_kiro_servers(agent, ("memory",), _is_own_entry)
    if removed:
        write_config(agent_path, agent)
        print(f"Removed memory entries ({', '.join(removed)}) from {agent_path}.")
    return bool(removed)


def _cmd_install_kiro(args: argparse.Namespace) -> None:
    """Patch Kiro agent config with memory MCP server and allowedTools."""
    agent_path = Path(args.agent_config).expanduser()

    if not agent_path.exists():
        print(f"error: {agent_path} does not exist", file=sys.stderr)
        sys.exit(1)

    try:
        agent = read_config(agent_path)
        global_config = read_config(Path.home() / ".kiro" / "settings" / "mcp.json")
        _patch_kiro_agent(agent, global_config, agent_path)
    except _CONFIG_ERRORS as exc:
        print(f"error: failed to update {agent_path}: {exc}", file=sys.stderr)
        sys.exit(1)


def _patch_kiro_agent(agent: dict[str, Any], global_config: dict[str, Any], agent_path: Path) -> None:
    """Add the memory server and its tool entries to a Kiro agent config, writing it if anything changed.

    The server entry is skipped when the global Kiro config already has one.
    """
    changed = False

    removed = _strip_kiro_servers(agent, _LEGACY_AGENT_SERVERS)
    if removed:
        changed = True
        print(f"Removed retired memory-agent entries ({', '.join(removed)}) from {agent_path}.")

    if "memory" in global_config.get("mcpServers", {}):
        print(f"{agent_path} already has memory MCP server.")
    else:
        changed |= _add_mcp_server(agent, ("mcpServers",), "memory", {"url": get_memory_url()}, str(agent_path))

    allowed: list[str] = agent.get("allowedTools", [])
    if "@memory" not in allowed:
        allowed.append("@memory")
        agent["allowedTools"] = allowed
        changed = True
        print(f"Added @memory to allowedTools in {agent_path}.")
    else:
        print(f"{agent_path} already has @memory in allowedTools.")

    tools: list[str] = agent.get("tools", [])
    if tools != ["*"] and "@memory" not in tools:
        tools.append("@memory")
        agent["tools"] = tools
        changed = True
        print(f"Added @memory to tools in {agent_path}.")

    if changed:
        write_config(agent_path, agent)


def _register_claude_code_server(claude_bin: str, name: str, url: str) -> None:
    """Add one user-scoped HTTP MCP server to Claude Code and allow its tools."""
    result = subprocess.run(
        [claude_bin, "mcp", "get", name],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode == 0:
        print(f"{name} MCP server already configured in Claude Code.")
    else:
        subprocess.run(
            [claude_bin, "mcp", "add", "--transport", "http", "--scope", "user", name, url],
            check=False,
        )
        print(f"Added {name} MCP server to Claude Code (url: {url}).")

    settings_path = Path.home() / ".claude" / "settings.json"
    settings = read_config(settings_path)
    permissions: dict[str, list[str]] = settings.setdefault("permissions", {})
    allow: list[str] = permissions.setdefault("allow", [])
    rule = f"mcp__{name}__*"
    if rule not in allow:
        allow.append(rule)
        write_config(settings_path, settings)
        print(f"Added {rule} to permissions.allow.")


def _is_own_listing(listing: str) -> bool:
    """Return whether an agent CLI's `mcp get` output points at an mcp-memory server."""
    return bool(_OWN_SERVER_URL_RE.search(listing))


def _any_listing(_listing: str) -> bool:
    return True


def _remove_cli_servers(
    cli_bin: str, remove: tuple[str, ...], names: tuple[str, ...], label: str, owned: Callable[[str], bool]
) -> dict[str, bool]:
    """Remove the named servers `owned` accepts with an agent's `mcp` CLI.

    Returns each registered name mapped to whether it was removed.
    """
    result: dict[str, bool] = {}
    for name in names:
        registered = subprocess.run([cli_bin, "mcp", "get", name], capture_output=True, text=True, check=False)
        if registered.returncode != 0:
            continue
        result[name] = (
            owned(registered.stdout) and subprocess.run([cli_bin, "mcp", *remove, name], check=False).returncode == 0
        )
        if result[name]:
            print(f"Removed {name} MCP server from {label}.")
    return result


def _remove_claude_code_servers(
    claude_bin: str | None, names: tuple[str, ...], owned: Callable[[str], bool] = _any_listing
) -> bool:
    """Remove the named servers `owned` accepts and their allow rules from Claude Code.

    Without `claude_bin`, only the allow rules are removed. Returns True if anything was removed.
    """
    registered = (
        _remove_cli_servers(claude_bin, ("remove", "--scope", "user"), names, "Claude Code", owned)
        if claude_bin
        else {}
    )
    found = any(registered.values())

    settings_path = Path.home() / ".claude" / "settings.json"
    settings = read_config(settings_path)
    permissions = settings.get("permissions", {})
    allow = permissions.get("allow", []) if isinstance(permissions, dict) else []
    stale = {f"mcp__{name}__*" for name in names if registered.get(name, True)}
    if isinstance(permissions, dict) and stale & set(allow):
        permissions["allow"] = [rule for rule in allow if rule not in stale]
        write_config(settings_path, settings)
        print(f"Removed {', '.join(sorted(stale & set(allow)))} from permissions.allow in {settings_path}.")
        found = True
    return found


def _cmd_install_claude_code() -> None:
    """Register the memory data server in Claude Code."""
    claude_bin = shutil.which("claude")
    if not claude_bin:
        print("error: claude not found on PATH", file=sys.stderr)
        sys.exit(1)

    try:
        _remove_claude_code_servers(claude_bin, _LEGACY_AGENT_SERVERS)
        _register_claude_code_server(claude_bin, "memory", get_memory_url())
    except _CONFIG_ERRORS as exc:
        print(f"error: failed to update Claude Code settings: {exc}", file=sys.stderr)
        sys.exit(1)


def _register_codex_server(codex_bin: str, name: str, url: str) -> None:
    """Add one HTTP MCP server to Codex if it is not already registered."""
    result = subprocess.run(
        [codex_bin, "mcp", "get", name],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode == 0:
        print(f"{name} MCP server already configured in Codex.")
    else:
        subprocess.run([codex_bin, "mcp", "add", name, "--url", url], check=False)
        print(f"Added {name} MCP server to Codex (url: {url}).")


def _remove_codex_servers(codex_bin: str, names: tuple[str, ...], owned: Callable[[str], bool] = _any_listing) -> bool:
    """Remove the named servers `owned` accepts from Codex. Returns True if any were removed."""
    return any(_remove_cli_servers(codex_bin, ("remove",), names, "Codex", owned).values())


def _cmd_install_codex() -> None:
    """Register the memory data server in Codex."""
    codex_bin = shutil.which("codex")
    if not codex_bin:
        print("error: codex not found on PATH", file=sys.stderr)
        sys.exit(1)

    _remove_codex_servers(codex_bin, _LEGACY_AGENT_SERVERS)
    _register_codex_server(codex_bin, "memory", get_memory_url())


def _register_antigravity_server(agy_bin: str, name: str, url: str) -> None:
    """Add one HTTP MCP server to Antigravity if it is not already registered."""
    result = subprocess.run(
        [agy_bin, "mcp", "list"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode == 0 and name in result.stdout:
        print(f"{name} MCP server already configured in Antigravity.")
    else:
        subprocess.run([agy_bin, "mcp", "add", name, url], check=False)
        print(f"Added {name} MCP server to Antigravity (url: {url}).")


def _antigravity_mcp_config_path() -> Path:
    """Return Antigravity's MCP config file."""
    return Path.home() / ".gemini" / "config" / "mcp_config.json"


def _cmd_install_antigravity() -> None:
    """Register the memory data server in Antigravity."""
    agy_bin = shutil.which("agy")
    url = get_memory_url()
    mcp_path = _antigravity_mcp_config_path()
    try:
        _remove_mcp_servers(mcp_path, ("mcpServers",))
        if not agy_bin:
            _register_mcp_server(
                mcp_path, ("mcpServers",), "memory", {"serverUrl": url, "disabled": False}, "Antigravity"
            )
    except _CONFIG_ERRORS as exc:
        print(f"error: failed to update {mcp_path}: {exc}", file=sys.stderr)
        sys.exit(1)
    if agy_bin:
        _register_antigravity_server(agy_bin, "memory", url)


def _default_copilot_mcp_config_path() -> Path:
    """Return the default VS Code MCP config path for this environment."""
    home = Path.home()
    if platform.system() == "Darwin":
        local_candidates = [home / "Library" / "Application Support" / "Code" / "User" / "mcp.json"]
    else:
        local_candidates = []
        if os.environ.get("WSL_DISTRO_NAME"):
            local_candidates += [
                home / ".vscode-server" / "data" / "User" / "mcp.json",
            ]
        if xdg_config_home := os.environ.get("XDG_CONFIG_HOME"):
            local_candidates.append(Path(xdg_config_home) / "Code" / "User" / "mcp.json")
        local_candidates.append(home / ".config" / "Code" / "User" / "mcp.json")

    for candidate in local_candidates:
        if candidate.exists():
            return candidate

    if os.environ.get("WSL_DISTRO_NAME"):
        win_user = os.environ.get("USERNAME") or os.environ.get("USER")
        if win_user:
            candidate = Path("/mnt/c/Users") / win_user / "AppData/Roaming/Code/User/mcp.json"
            if candidate.exists():
                return candidate
        matches = sorted(Path("/mnt/c/Users").glob("*/AppData/Roaming/Code/User/mcp.json"))
        if matches:
            return matches[0]
    return local_candidates[0]


def _cmd_uninstall_copilot(args: argparse.Namespace) -> None:
    """Remove the memory servers from VS Code Copilot MCP config."""
    mcp_path = Path(args.mcp_config).expanduser() if args.mcp_config else _default_copilot_mcp_config_path()
    try:
        _remove_mcp_servers(mcp_path, ("servers",), ("memory", *_LEGACY_AGENT_SERVERS))
    except _CONFIG_ERRORS as exc:
        print(f"error: failed to update {mcp_path}: {exc}", file=sys.stderr)
        sys.exit(1)


def _pi_mcp_config_path() -> Path:
    """Return pi's global MCP config, in the pi agent folder."""
    return get_pi_agent_dir() / "mcp.json"


def _register_mcp_server(
    path: Path, servers_path: tuple[str, ...], name: str, entry: dict[str, object], label: str
) -> None:
    """Add one MCP server entry under `servers_path` in a JSON or JSONC config file if missing."""
    config = read_config(path)
    if _add_mcp_server(config, servers_path, name, entry, label):
        write_config(path, config)


def _add_mcp_server(
    config: dict[str, Any], servers_path: tuple[str, ...], name: str, entry: dict[str, object], label: str
) -> bool:
    """Add one MCP server entry under `servers_path` in a loaded config if missing. Returns whether it changed.

    An existing entry keeps its settings. Its URL takes `entry`'s when it is another local mcp-memory URL.
    Pi's legacy `directTools` and `toolPrefix` keys are dropped.
    """
    servers = config
    for index, key in enumerate(servers_path):
        servers_obj = servers.setdefault(key, {})
        if not isinstance(servers_obj, dict):
            msg = f"{label} config has non-object '{'.'.join(servers_path[: index + 1])}'"
            raise TypeError(msg)
        servers = servers_obj
    existing = servers.get(name)
    if isinstance(existing, dict):
        stale = {
            key: url
            for key in ("url", "serverUrl")
            if (url := entry.get(key))
            and isinstance(old := existing.get(key), str)
            and old != url
            and _OWN_SERVER_URL_RE.fullmatch(old)
        }
        legacy = {"directTools", "toolPrefix"} & existing.keys()
        existing.update(stale)
        for key in legacy:
            del existing[key]
        if stale:
            print(f"Updated {name} MCP server URL in {label} to {', '.join(map(str, stale.values()))}.")
        else:
            print(f"{name} MCP server already configured in {label}.")
        return bool(stale or legacy)
    if existing is not None:
        print(f"{name} MCP server already configured in {label}.")
        return False

    servers[name] = entry
    print(f"Added {name} MCP server to {label} (url: {entry.get('url', entry.get('serverUrl'))}).")
    return True


def _cmd_install_pi() -> None:
    """Register memory servers in pi's global MCP config."""
    mcp_path = _pi_mcp_config_path()
    try:
        _remove_mcp_servers(mcp_path, ("mcpServers",))
        _register_mcp_server(mcp_path, ("mcpServers",), "memory", {"url": get_memory_url()}, "Pi")
    except _CONFIG_ERRORS as exc:
        print(f"error: failed to update {mcp_path}: {exc}", file=sys.stderr)
        sys.exit(1)


def _opencode_config_dir() -> Path:
    """Return opencode's global config dir: `$OPENCODE_CONFIG_DIR`, else `$XDG_CONFIG_HOME/opencode`."""
    if config_dir := os.environ.get("OPENCODE_CONFIG_DIR"):
        return Path(config_dir).expanduser()
    xdg = os.environ.get("XDG_CONFIG_HOME")
    return (Path(xdg).expanduser() if xdg else Path.home() / ".config") / "opencode"


def _opencode_has_server(config: dict[str, object], name: str) -> bool:
    mcp = config.get("mcp")
    if not isinstance(mcp, dict):
        return False
    servers = mcp.get("servers")
    return name in mcp or (isinstance(servers, dict) and name in servers)


def _cmd_install_opencode() -> None:
    """Register the memory server in opencode's global `opencode.json`.

    opencode merges `opencode.json` and `opencode.jsonc`, so a commented
    `opencode.jsonc` is only read, never rewritten.
    """
    config_dir = _opencode_config_dir()
    jsonc = config_dir / "opencode.jsonc"
    config_path = config_dir / "opencode.json"
    entry: dict[str, object] = {"type": "remote", "url": get_memory_url()}
    try:
        for path in (jsonc, config_path):
            if _opencode_has_server(read_config(path), "memory"):
                print("memory MCP server already configured in opencode.")
                return
        _register_mcp_server(config_path, ("mcp", "servers"), "memory", entry, "opencode")
    except _CONFIG_ERRORS as exc:
        print(f"error: failed to update {config_path}: {exc}", file=sys.stderr)
        sys.exit(1)


_TEARDOWN_AGENTS = ("antigravity", "claude-code", "codex", "copilot", "kiro", "opencode", "pi")


def _cmd_teardown(args: argparse.Namespace) -> None:
    """Undo setup-service and install: remove the service and the memory server entries, keeping the database."""
    name = ("memory",)
    steps: dict[str, list[tuple[object, Callable[[], bool]]]] = {
        "claude-code": [
            (
                Path.home() / ".claude" / "settings.json",
                functools.partial(_remove_claude_code_servers, shutil.which("claude"), name, _is_own_listing),
            )
        ],
        "codex": [],
        "kiro": [
            (kiro, functools.partial(_remove_kiro_servers, kiro))
            for kiro in (Path(path).expanduser() for path in args.kiro_agent_config)
        ],
    }
    if codex_bin := shutil.which("codex"):
        steps["codex"].append(("Codex", functools.partial(_remove_codex_servers, codex_bin, name, _is_own_listing)))
    for agent, path, key in [
        ("antigravity", _antigravity_mcp_config_path(), ("mcpServers",)),
        ("pi", _pi_mcp_config_path(), ("mcpServers",)),
        ("copilot", _default_copilot_mcp_config_path(), ("servers",)),
        ("opencode", _opencode_config_dir() / "opencode.json", ("mcp", "servers")),
    ]:
        steps[agent] = [(path, functools.partial(_remove_mcp_servers, path, key, name, _is_own_entry))]
    agents = args.agent or steps
    if "kiro" in (args.agent or ()) and not args.kiro_agent_config:
        print("warning: --agent kiro needs --kiro-agent-config, skipped Kiro", file=sys.stderr)
    if "kiro" not in agents and args.kiro_agent_config:
        print("warning: --kiro-agent-config is ignored because --agent leaves out kiro", file=sys.stderr)
    found = [] if args.keep_service else [_remove_service()]
    skipped = False
    for label, remove in itertools.chain.from_iterable(steps[agent] for agent in agents):
        try:
            found.append(remove())
        except _CONFIG_ERRORS:
            print(f"warning: could not update {label}, skipped it", file=sys.stderr)
            skipped = True
    if skipped:
        sys.exit(1)
    if not any(found):
        print("Nothing to tear down.")


def _add_utils_parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add the `utils` command group of maintenance and diagnostic subcommands."""
    utils = sub.add_parser("utils", help="Maintenance and diagnostic commands")
    utils_sub = utils.add_subparsers(dest="utils_command", required=True)

    migrate = utils_sub.add_parser(
        "migrate-db",
        help="Move the database to the default location and repoint the service",
    )
    migrate.add_argument(
        "--source",
        default=None,
        help="Source database path (default: auto-detected from the installed service)",
    )

    restore = utils_sub.add_parser("restore", help="Replace the local database with a backup (server must be stopped)")
    restore.add_argument("backup_file")

    audit = utils_sub.add_parser("audit", help="Report structural memory-graph hygiene issues as JSON (read-only)")
    scope = audit.add_mutually_exclusive_group(required=True)
    scope.add_argument("--project", help="Audit a single project scope")
    scope.add_argument("--all-projects", action="store_true", help="Audit every project scope")
    audit.add_argument(
        "--propose-plan",
        action="store_true",
        help="Emit a structured plan of tool calls to fix findings, instead of the raw report",
    )
    audit.add_argument(
        "--apply",
        action="store_true",
        help="Implies --propose-plan: first apply the safe (needs_review false) steps and archive stale entities",
    )

    evaluate_cmd = utils_sub.add_parser(
        "eval",
        help="Report search-ranking quality over recorded retrieval telemetry (read-only)",
    )
    evaluate_cmd.add_argument(
        "--k",
        type=int,
        default=10,
        help="Rank cutoff for precision@k (default: 10)",
    )
    retention_days = get_surfaced_retention_days()
    retention_note = (
        "telemetry is never pruned, so this reaches back to the oldest recorded retrieval"
        if retention_days < 0
        else f"telemetry is pruned after ~{retention_days} days, so this cannot reach further back"
    )
    evaluate_cmd.add_argument(
        "--since",
        default=None,
        help=(
            "Only score retrievals surfaced on or after this point (relative "
            f"'30m'/'1h'/'7d'/'2w'/'3mo' or ISO date); {retention_note}"
        ),
    )
    evaluate_cmd.add_argument(
        "--min-content-tokens",
        type=int,
        default=0,
        help=(
            "Exclude queries with fewer whitespace-separated tokens than this (e.g. the "
            "single word 'task') from the labelled set (default: 0, no filtering)"
        ),
    )

    metrics_cmd = utils_sub.add_parser(
        "metrics", help="Report per-tool usage metrics (byte-size proxies and option frequency)."
    )
    metrics_cmd.add_argument(
        "--since",
        default=None,
        help=("Only include calls on or after this instant (relative '30m'/'1h'/'7d'/'2w'/'3mo' or ISO date)."),
    )

    utils_sub.add_parser("telemetry-flush", help="Send the running server's pending usage telemetry now")


def _build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser."""
    parser = argparse.ArgumentParser(prog="mcp-memory", description="MCP memory server")
    parser.add_argument("--version", action="version", version=f"%(prog)s {version('mcp-memory')}")
    sub = parser.add_subparsers(dest="command")

    setup = sub.add_parser("setup-service", help="Install as a persistent background service")
    setup.add_argument(
        "--port",
        default=resolve_port(),
        help=(
            "HTTP port (default: MCP_MEMORY_PORT, else port in the config file,"
            f" else the installed service's port, else {_DEFAULT_PORT})"
        ),
    )
    setup.add_argument(
        "--db-path",
        default=str(get_db_path()),
        help=(
            "Database path (default: MCP_MEMORY_DB_PATH, else db_path in the config file,"
            " else memory.db in the data folder)"
        ),
    )

    sub.add_parser("restart", help="Restart the running background service")

    dream = sub.add_parser(
        "dream",
        help="Run a dream pass now on the running server, or a heavy dream with you on a terminal",
    )
    dream.add_argument("tier", choices=["light", "heavy"], help="Dream tier to run")
    dream.add_argument("--detach", action="store_true", help="Start the pass and return without following it")
    dream.add_argument("--wait", action="store_true", help=argparse.SUPPRESS)

    _add_utils_parser(sub)

    settings = sub.add_parser("settings", help="Show the settings of the config file")
    settings_sub = settings.add_subparsers(dest="settings_command", required=True)
    settings_sub.add_parser("schema", help="Print the JSON schema of the config file settings")

    export_cmd = sub.add_parser("export", help="Export the entire memory database to a JSON file")
    export_cmd.add_argument("output_path")

    import_cmd = sub.add_parser("import", help="Merge selected projects from a JSON export into the local database")
    import_cmd.add_argument("input_path")
    import_cmd.add_argument(
        "--project",
        default=None,
        help="Comma-separated project names to import (omit to list available projects)",
    )
    import_cmd.add_argument("--dry-run", action="store_true")

    install = sub.add_parser("install", help="Patch agent config with memory MCP server")
    install.add_argument(
        "target",
        choices=["kiro", "claude-code", "codex", "antigravity", "pi", "opencode"],
        help="Agent to install for.",
    )
    install.add_argument(
        "agent_config",
        nargs="?",
        help="Path to the Kiro agent JSON file to patch (required for kiro).",
    )
    teardown = sub.add_parser(
        "teardown", help="Remove the background service and the memory MCP server from agent config (keeps data)"
    )
    teardown.add_argument(
        "--kiro-agent-config",
        action="append",
        default=[],
        help="Path to a Kiro agent JSON file to remove the server from. Repeat for several.",
    )
    teardown.add_argument(
        "--agent",
        action="append",
        choices=_TEARDOWN_AGENTS,
        help="Only remove the server from this agent's config. Repeat for several. Default: every agent.",
    )
    teardown.add_argument("--keep-service", action="store_true", help="Leave the background service installed.")

    uninstall = sub.add_parser("uninstall", help="Remove the memory MCP server from agent config")
    uninstall.add_argument("target", choices=["copilot"], help="Agent to uninstall from.")
    uninstall.add_argument(
        "--mcp-config",
        default=None,
        help=(
            "Path to VS Code mcp.json "
            "(default: current-OS VS Code user config path (Linux/XDG/macOS); "
            "else WSL Windows fallback under /mnt/c/Users)"
        ),
    )

    return parser


def _cmd_install(args: argparse.Namespace, parser: argparse.ArgumentParser) -> None:
    """Dispatch the `install` subcommand to its target-specific handler."""
    _adopt_env_settings()
    _remove_legacy_agent_service()
    if args.target == "claude-code":
        _cmd_install_claude_code()
    elif args.target == "codex":
        _cmd_install_codex()
    elif args.target == "antigravity":
        _cmd_install_antigravity()
    elif args.target == "pi":
        _cmd_install_pi()
    elif args.target == "opencode":
        _cmd_install_opencode()
    else:
        if not args.agent_config:
            parser.error("agent_config is required for kiro")
        _cmd_install_kiro(args)


def _cmd_utils(args: argparse.Namespace) -> None:
    """Dispatch the `utils` subcommand to its handler."""
    handlers: dict[str, Callable[[argparse.Namespace], None]] = {
        "migrate-db": _cmd_migrate_db,
        "restore": _cmd_restore,
        "audit": _cmd_audit,
        "eval": _cmd_eval,
        "metrics": _cmd_metrics,
        "telemetry-flush": _cmd_telemetry_flush,
    }
    handlers[args.utils_command](args)


def main() -> None:
    """CLI entry point: no args = serve, setup-service = install as service."""
    parser = _build_parser()
    args = parser.parse_args()

    if args.command == "setup-service":
        _cmd_setup_service(args)
    elif args.command == "restart":
        _cmd_restart()
    elif args.command == "dream":
        _cmd_dream(args)
    elif args.command == "utils":
        _cmd_utils(args)
    elif args.command == "settings":
        print(json.dumps(settings_export()["schema"], indent=2))
    elif args.command == "export":
        _cmd_export(args)
    elif args.command == "import":
        _cmd_import(args)
    elif args.command == "install":
        _cmd_install(args, parser)
    elif args.command == "teardown":
        _cmd_teardown(args)
    elif args.command == "uninstall":
        _cmd_uninstall_copilot(args)
    else:
        from .server import main as serve

        serve()
