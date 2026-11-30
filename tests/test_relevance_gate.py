"""Tests for the shared refusal gate and its use by /ask and the evaluation."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import backend.main as main_module
import backend.pipeline as pipeline_module
from backend.config import Settings, get_settings
from backend.evaluation import evaluate as evaluate_module
from backend.models.search import SearchResult
from backend.retrieval.policy_graph import PolicyGraph
from backend.retrieval.relevance_gate import GRAPH_EXPANDED_FLAG, decide_refusal
from tests.test_api import make_result

THRESHOLD = -5.65


def result(score: float, expanded: bool = False, chunk_id: str = "c1") -> SearchResult:
    """Build a result with a given score, optionally flagged as graph-expanded."""
    item = make_result(score)
    item.chunk_id = chunk_id
    if expanded:
        item.metadata = {**item.metadata, GRAPH_EXPANDED_FLAG: True}
    return item


def test_refuses_when_no_results() -> None:
    decision = decide_refusal([], "hybrid_rerank", THRESHOLD)
    assert decision.refuse and decision.reason == "no_results"


def test_refuses_below_threshold_and_answers_at_or_above() -> None:
    assert decide_refusal([result(-5.66)], "hybrid_rerank", THRESHOLD).refuse
    at_threshold = decide_refusal([result(THRESHOLD)], "hybrid_rerank", THRESHOLD)
    assert not at_threshold.refuse and at_threshold.best_score == THRESHOLD


def test_negative_logit_above_threshold_is_not_refused() -> None:
    """Relevant in-scope questions can score below zero; zero is not a boundary."""
    assert not decide_refusal([result(-4.17)], "hybrid_rerank", THRESHOLD).refuse


def test_uses_best_score_across_results() -> None:
    results = [result(-9.0, chunk_id="a"), result(2.0, chunk_id="b")]
    assert not decide_refusal(results, "hybrid_rerank", THRESHOLD).refuse


def test_graph_expanded_chunks_cannot_rescue_irrelevant_retrieval() -> None:
    """Expanded chunks have a fixed placeholder score and must not count as evidence."""
    results = [result(-11.0, chunk_id="a"), result(0.5, expanded=True, chunk_id="b")]
    decision = decide_refusal(results, "hybrid_rerank", THRESHOLD)
    assert decision.refuse and decision.best_score == -11.0


def test_only_expanded_chunks_means_no_evidence() -> None:
    assert decide_refusal([result(0.5, expanded=True)], "hybrid_rerank", THRESHOLD).reason == "no_results"


def test_non_reranked_modes_only_check_for_empty_results() -> None:
    assert not decide_refusal([result(0.016)], "hybrid", THRESHOLD).refuse
    assert decide_refusal([], "bm25", THRESHOLD).refuse


def test_threshold_is_configurable_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RELEVANCE_SCORE_THRESHOLD", "-1.5")
    assert Settings().relevance_score_threshold == -1.5


def test_default_threshold_is_a_logit_midpoint_not_a_probability_cutoff(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("RELEVANCE_SCORE_THRESHOLD", raising=False)
    assert Settings(_env_file=None).relevance_score_threshold == THRESHOLD
    assert get_settings() is not None


def test_graph_expansion_marks_added_chunks(tmp_path: Path) -> None:
    from backend.models.document import DocumentChunk

    graph = PolicyGraph(tmp_path / "graph.json")
    leave = DocumentChunk(
        id="leave", content="Employees receive 24 annual leave days.", source="Leave_Policy_v2.pdf",
        page=1, section="General", doc_id="leave_policy", version="2.0",
        effective_date="2025-04-01", status="active",
    )
    wfh = DocumentChunk(
        id="wfh", content="Unauthorized remote work is subject to the Annual Leave Policy.",
        source="WFH_Policy.pdf", page=2, section="General", doc_id="wfh_policy", version="1.0",
        effective_date="2024-06-01", status="active",
    )
    graph.rebuild([leave, wfh])
    seed = result(-11.0, chunk_id="wfh")
    expanded, links = graph.expand([seed])
    assert links and expanded[-1].metadata[GRAPH_EXPANDED_FLAG] is True
    assert decide_refusal(expanded, "hybrid_rerank", THRESHOLD).refuse


@pytest.fixture
def api_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    settings = Settings(
        base_dir=tmp_path,
        documents_dir=Path("documents"),
        vectorstore_dir=Path("vectorstore"),
        relevance_score_threshold=THRESHOLD,
    )
    monkeypatch.setattr(main_module, "get_settings", lambda: settings)
    return TestClient(main_module.app)


def test_ask_refuses_when_only_graph_expanded_chunk_scores_high(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    results = [result(-11.0, chunk_id="a"), result(0.5, expanded=True, chunk_id="b")]
    monkeypatch.setattr(pipeline_module, "search_across_documents", lambda **kw: (results, []))
    monkeypatch.setattr(main_module, "_policy_registry", lambda: None)
    monkeypatch.setattr(
        main_module, "get_answer_generator", lambda: pytest.fail("LLM must not be called")
    )
    data = api_client.post("/ask", json={"query": "What is the capital of France?"}).json()
    assert data["refused"] is True and data["citations"] == []


def test_ask_and_evaluation_share_the_same_gate_function() -> None:
    assert main_module.run_ask_pipeline is evaluate_module.run_ask_pipeline is pipeline_module.run_ask_pipeline
    assert pipeline_module.decide_refusal is decide_refusal


# --- End-to-end /ask with REAL graph expansion (temporary graph, mocked retrieval/LLM) ---


@pytest.fixture
def graph_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """/ask client wired to a real temporary PolicyGraph in which WFH links to Leave."""
    from backend.models.document import DocumentChunk
    import backend.retrieval.policy_graph as graph_module

    settings = Settings(
        base_dir=tmp_path,
        documents_dir=Path("documents"),
        vectorstore_dir=Path("vectorstore"),
        relevance_score_threshold=THRESHOLD,
    )
    graph = PolicyGraph(tmp_path / "policy_graph.json")
    graph.rebuild([
        DocumentChunk(
            id="leave", content="Employees receive 24 annual leave days.",
            source="Leave_Policy_v2.pdf", page=1, section="Leave", doc_id="leave_policy",
            version="2.0", effective_date="2025-04-01", status="active",
        ),
        DocumentChunk(
            id="wfh", content="Unauthorized remote work is subject to the Annual Leave Policy.",
            source="WFH_Policy.pdf", page=2, section="Override", doc_id="wfh_policy",
            version="1.2", effective_date="2024-06-01", status="active",
        ),
    ])
    monkeypatch.setattr(main_module, "get_settings", lambda: settings)
    monkeypatch.setattr(main_module, "_policy_registry", lambda: None)
    monkeypatch.setattr(graph_module, "get_policy_graph", lambda: graph)
    return TestClient(main_module.app)


def wfh_hit(score: float) -> SearchResult:
    item = make_result(score)
    item.chunk_id, item.source, item.page = "wfh", "WFH_Policy.pdf", 2
    item.content = "Unauthorized remote work is subject to the Annual Leave Policy."
    return item


def test_cross_document_question_is_answered_when_graph_adds_a_chunk(
    graph_api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A relevant retrieval plus a graph-expanded chunk must still reach the LLM and be cited."""
    monkeypatch.setattr(main_module, "hybrid_search", lambda **kw: [wfh_hit(4.8)])
    seen: dict = {}

    class Generator:
        def generate(self, query: str, chunks: list[SearchResult]) -> str:
            seen["chunks"] = chunks
            return "Unauthorized remote days are deducted from annual leave."

    monkeypatch.setattr(main_module, "get_answer_generator", lambda: Generator())
    data = graph_api.post("/ask", json={"query": "How does the leave policy interact with remote work?"}).json()

    assert data["refused"] is False
    assert data["links_used"], "graph expansion should have linked WFH to Leave"
    assert any(c.metadata.get(GRAPH_EXPANDED_FLAG) for c in seen["chunks"])
    assert {c["document"] for c in data["citations"]} == {"WFH_Policy.pdf", "Leave_Policy_v2.pdf"}


def test_out_of_scope_question_is_refused_even_when_graph_expansion_adds_a_chunk(
    graph_api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Weak retrieval that happens to hit a linked chunk must still refuse without calling the LLM."""
    monkeypatch.setattr(main_module, "hybrid_search", lambda **kw: [wfh_hit(-11.0)])
    monkeypatch.setattr(
        main_module, "get_answer_generator", lambda: pytest.fail("LLM must not be called")
    )
    data = graph_api.post("/ask", json={"query": "What is the capital of France?"}).json()

    assert data["refused"] is True
    assert data["links_used"], "expansion must really have added a chunk for this test to mean anything"
    assert any(c["score"] == 0.5 for c in data["retrieved_chunks"])
    assert data["citations"] == []


def test_ask_returns_504_for_timeout_and_503_for_connection_error(
    graph_api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from backend.generation.answer_generator import OllamaTimeoutError, OllamaUnavailableError

    monkeypatch.setattr(main_module, "hybrid_search", lambda **kw: [wfh_hit(4.8)])

    class Failing:
        def __init__(self, error: Exception) -> None:
            self.error = error

        def generate(self, query: str, chunks: list[SearchResult]) -> str:
            raise self.error

    monkeypatch.setattr(main_module, "get_answer_generator", lambda: Failing(OllamaTimeoutError("still generating")))
    timeout = graph_api.post("/ask", json={"query": "How many leave days?"})
    assert timeout.status_code == 504 and "still generating" in timeout.json()["detail"]

    monkeypatch.setattr(main_module, "get_answer_generator", lambda: Failing(OllamaUnavailableError("Ollama is unavailable")))
    down = graph_api.post("/ask", json={"query": "How many leave days?"})
    assert down.status_code == 503 and "unavailable" in down.json()["detail"]
