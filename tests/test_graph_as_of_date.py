"""Graph-linked chunks must respect the same ``as_of_date`` as the initial search.

Uses the real version filter (``HybridSearchEngine``), real BM25 index, real policy graph and the
real pipeline, all in ``tmp_path``. BM25 mode needs no embedding or reranker model.
"""

from datetime import date
from pathlib import Path

import pytest

from backend.config import Settings
from backend.mlops import index_manager
from backend.models.api import AskRequest
from backend.models.document import DocumentChunk
from backend.pipeline import run_ask_pipeline
from backend.retrieval.bm25_index import BM25Index
from backend.retrieval.hybrid_search import HybridSearchEngine
from backend.retrieval.policy_graph import PolicyGraph


def _chunk(chunk_id: str, source: str, doc_id: str, version: str, effective: str, content: str,
           status: str = "active") -> DocumentChunk:
    return DocumentChunk(
        id=chunk_id, content=content, source=source, page=1, section="General",
        doc_id=doc_id, version=version, effective_date=effective, status=status,
    )


LEAVE_V1 = _chunk("leave-v1", "Leave_Policy_v1.pdf", "leave_policy", "1.0", "2024-01-01",
                  "Employees receive 20 annual leave days.", status="superseded")
LEAVE_V2 = _chunk("leave-v2", "Leave_Policy_v2.pdf", "leave_policy", "2.0", "2025-04-01",
                  "Employees receive 24 annual leave days.")
WFH = _chunk("wfh", "WFH_Policy.pdf", "wfh_policy", "1.2", "2024-06-01",
             "Unauthorized remote work abroad is subject to the Annual Leave Policy.")


def _ask(tmp_path: Path, chunks, as_of_date, query: str = "unauthorized remote work abroad"):
    bm25 = BM25Index(index_path=tmp_path / "bm25.pkl")
    bm25.index_chunks(chunks)
    engine = HybridSearchEngine(vector_store=object(), bm25_index=bm25, reranker=object())
    graph = PolicyGraph(tmp_path / "policy_graph.json")
    graph.rebuild(chunks)
    return run_ask_pipeline(
        AskRequest(query=query, mode="bm25", top_k=1, as_of_date=as_of_date),
        search_fn=engine.search, generator_factory=lambda: None, threshold=-5.65,
        graph=graph, generate=False,
    )


def test_2024_question_gets_only_passages_in_effect_in_2024(tmp_path: Path) -> None:
    outcome = _ask(tmp_path, [LEAVE_V1, LEAVE_V2, WFH], date(2024, 9, 1))

    returned = {r.chunk_id: str(r.effective_date) for r in outcome.results}
    assert all(effective <= "2024-09-01" for effective in returned.values()), returned
    # The link is kept, but points at the leave version that applied then.
    assert set(returned) == {"wfh", "leave-v1"}
    assert [link.target_document for link in outcome.response.links_used] == ["Leave_Policy_v1.pdf"]


def test_link_is_dropped_when_the_target_policy_did_not_exist_yet(tmp_path: Path) -> None:
    outcome = _ask(tmp_path, [LEAVE_V2, WFH], date(2024, 9, 1))

    assert [r.chunk_id for r in outcome.results] == ["wfh"]
    assert outcome.response.links_used == []


def test_without_as_of_date_the_current_version_is_linked(tmp_path: Path) -> None:
    outcome = _ask(tmp_path, [LEAVE_V1, LEAVE_V2, WFH], None)

    assert {r.chunk_id for r in outcome.results} == {"wfh", "leave-v2"}


def test_old_graph_file_never_links_a_later_version(tmp_path: Path) -> None:
    """A graph saved without superseded chunks drops the dated link instead of using v2."""
    wfh_hit = _ask(tmp_path, [LEAVE_V1, LEAVE_V2, WFH], None).results[0]
    graph = PolicyGraph(tmp_path / "policy_graph.json")
    del graph.data["superseded_nodes"]
    assert wfh_hit.chunk_id == "wfh" and graph.is_stale([LEAVE_V1, LEAVE_V2, WFH])

    expanded, links = graph.expand([wfh_hit], as_of_date=date(2024, 9, 1))

    assert [r.chunk_id for r in expanded] == ["wfh"] and links == []


@pytest.mark.parametrize("damage", ["old format", "foreign chunks"])
def test_startup_check_repairs_a_graph_out_of_step_with_the_index(damage: str, tmp_path: Path) -> None:
    settings = Settings(vectorstore_dir=tmp_path)
    bm25 = BM25Index(index_path=tmp_path / "bm25.pkl")
    bm25.index_chunks([LEAVE_V1, LEAVE_V2, WFH])
    graph = PolicyGraph(tmp_path / "policy_graph.json")
    graph.rebuild(bm25.chunks)
    if damage == "old format":
        del graph.data["superseded_nodes"]
    else:
        graph.rebuild([LEAVE_V2])

    class Store:
        def count(self) -> int:
            return 3

    index_manager.ensure_index_current(settings, Store(), bm25, graph)

    assert not graph.is_stale(bm25.chunks) and "leave-v1" in graph.data["superseded_nodes"]
    assert graph.data["edges"]
