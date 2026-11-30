"""Point the user's home and the shared root at a throwaway folder and clear mcp-memory settings before any module reads them."""

import atexit
import os
from pathlib import Path
import shutil
import tempfile

_SCRATCH_HOME = Path(tempfile.mkdtemp(prefix="mcp-memory-tests-"))
atexit.register(shutil.rmtree, _SCRATCH_HOME, ignore_errors=True)
os.environ["HOME"] = str(_SCRATCH_HOME)
os.environ["LLM_PROMPTS_HOME"] = str(_SCRATCH_HOME / "llm-prompts")
os.environ.pop("XDG_DATA_HOME", None)
for _name in [name for name in os.environ if name.startswith(("MCP_MEMORY_", "MCP_DREAM_", "MCP_AUTO_VOTE_"))]:
    os.environ.pop(_name)
