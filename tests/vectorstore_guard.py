"""Make any test that touches the real vector store fail loudly.

Two layers: an audit hook that stops Python-level file and SQLite access before it happens,
and a size/modification-time snapshot that also catches writes made by native code (Chroma).
"""

import os
import sys
from pathlib import Path
from typing import Dict, List, Tuple

REAL_VECTORSTORE = Path(__file__).resolve().parents[1] / "backend" / "data" / "vectorstore"
_PREFIX = os.path.normcase(str(REAL_VECTORSTORE))
_EVENTS = {"open", "sqlite3.connect", "os.mkdir", "os.remove", "os.rename", "os.rmdir", "shutil.rmtree"}

violations: List[str] = []


def _inside_real_store(value: object) -> bool:
    if not isinstance(value, (str, bytes, os.PathLike)):
        return False
    path = os.path.normcase(os.path.abspath(os.fsdecode(value)))
    return path == _PREFIX or path.startswith(_PREFIX + os.sep)


def _hook(event: str, args: tuple) -> None:
    if event not in _EVENTS:
        return
    for value in args[:2]:
        if _inside_real_store(value):
            message = f"{event} on the real vector store: {os.fsdecode(value)}"
            violations.append(message)
            raise RuntimeError(f"Tests must use temporary storage ({message})")


def install() -> None:
    sys.addaudithook(_hook)


def snapshot() -> Dict[str, Tuple[int, int]]:
    """(size, modification time) of every file in the real vector store."""
    found: Dict[str, Tuple[int, int]] = {}
    for folder, _, files in os.walk(REAL_VECTORSTORE):
        for name in files:
            path = os.path.join(folder, name)
            status = os.stat(path)
            found[os.path.relpath(path, REAL_VECTORSTORE)] = (status.st_size, status.st_mtime_ns)
    return found
