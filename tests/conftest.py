"""Test-wide safety: tests never write to the real request log or touch the real vector store."""

import importlib
import os
import tempfile
from pathlib import Path

import pytest

from tests import vectorstore_guard

# Must be set before any backend module reads the settings (the app builds them at import time).
os.environ.setdefault("ASK_LOG_PATH", str(Path(tempfile.gettempdir()) / "hr_navigator_tests" / "ask_requests.jsonl"))
os.environ.setdefault("AUTO_REBUILD_INDEX", "false")
# Covers import time and module-scoped fixtures; each test then gets its own folder below.
os.environ["VECTORSTORE_DIR"] = tempfile.mkdtemp(prefix="hr_navigator_vectorstore_")
vectorstore_guard.install()


@pytest.fixture(autouse=True)
def isolated_vectorstore(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch):
    """Point the policy graph, vector store and BM25 defaults at a fresh temporary folder."""
    from backend.config import get_settings
    from backend.embeddings import vector_store
    from backend.retrieval import bm25_index

    # The package also exports a function called hybrid_search, so import the module by name.
    engine_module = importlib.import_module("backend.retrieval.hybrid_search")

    directory = tmp_path_factory.mktemp("vectorstore")
    monkeypatch.setenv("VECTORSTORE_DIR", str(directory))
    get_settings.cache_clear()
    monkeypatch.setattr(vector_store, "_vector_store_instance", None)
    monkeypatch.setattr(bm25_index, "_bm25_instance", None)
    monkeypatch.setattr(engine_module, "_engine_instance", None)
    before = vectorstore_guard.snapshot()

    yield directory

    get_settings.cache_clear()
    found, vectorstore_guard.violations[:] = list(vectorstore_guard.violations), []
    if vectorstore_guard.snapshot() != before:
        found.append("files in backend/data/vectorstore changed during the test")
    if found:
        pytest.fail("Real vector store touched: " + "; ".join(dict.fromkeys(found)))
