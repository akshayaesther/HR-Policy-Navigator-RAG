"""Test-wide safety: tests never write to the real request log or rebuild the real index."""

import os
import tempfile
from pathlib import Path

# Must be set before any backend module reads the settings (the app builds them at import time).
os.environ.setdefault("ASK_LOG_PATH", str(Path(tempfile.gettempdir()) / "hr_navigator_tests" / "ask_requests.jsonl"))
os.environ.setdefault("AUTO_REBUILD_INDEX", "false")
