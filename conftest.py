"""Point the user's home and the shared root at a throwaway folder and clear mcp-memory settings before any module reads them."""

import atexit
import os
from pathlib import Path
import shutil
import sys
import tempfile


def _user_cache_dir() -> Path:
    """The per-user cache folder Playwright installs its browsers under on this platform."""
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches"
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")


os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(_user_cache_dir() / "ms-playwright"))
_SCRATCH_HOME = Path(tempfile.mkdtemp(prefix="mcp-memory-tests-"))
atexit.register(shutil.rmtree, _SCRATCH_HOME, ignore_errors=True)
os.environ["HOME"] = str(_SCRATCH_HOME)
os.environ["LLM_PROMPTS_HOME"] = str(_SCRATCH_HOME / "llm-prompts")
os.environ.pop("XDG_DATA_HOME", None)
for _name in [name for name in os.environ if name.startswith(("MCP_MEMORY_", "MCP_DREAM_", "MCP_AUTO_VOTE_"))]:
    os.environ.pop(_name)
