"""The safeguard itself: default paths are temporary and the real vector store is blocked."""

import sqlite3

import pytest

from backend.config import get_settings
from backend.retrieval.policy_graph import PolicyGraph, get_policy_graph
from tests import vectorstore_guard

REAL = vectorstore_guard.REAL_VECTORSTORE


def test_default_storage_is_temporary(isolated_vectorstore) -> None:
    assert get_settings().get_resolved_vectorstore_dir() == isolated_vectorstore
    assert get_policy_graph().graph_path.parent == isolated_vectorstore


@pytest.mark.parametrize(
    "touch",
    [
        lambda: PolicyGraph(REAL / "policy_graph.json"),
        lambda: open(REAL / "guard_probe.txt", "w"),
        lambda: sqlite3.connect(REAL / "chroma.sqlite3"),
    ],
    ids=["policy-graph", "file", "sqlite"],
)
def test_touching_the_real_store_fails(touch) -> None:
    with pytest.raises(RuntimeError, match="temporary storage"):
        touch()
    assert vectorstore_guard.violations
    vectorstore_guard.violations.clear()  # expected here, so the autouse check must not fail
    assert not (REAL / "guard_probe.txt").exists()
