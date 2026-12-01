"""Tests for evaluation dataset integrity and deterministic metrics."""

from backend.evaluation.evaluate import citation_pass, hit_pass, load_dataset
from backend.models.search import SearchResult


def test_evaluation_dataset_has_required_coverage() -> None:
    dataset = load_dataset()
    assert len(dataset) == 30
    assert sum(item["type"] == "out-of-scope" for item in dataset) >= 5
    assert sum(item["type"] == "cross-document" for item in dataset) >= 3
    assert sum(item["type"] == "version" or "as_of_date" in item for item in dataset) >= 3


def test_cross_document_hit_uses_primary_pair_and_citation_requires_all_pairs() -> None:
    item = {
        "question": "test",
        "expected_source": "WFH_Policy.pdf",
        "expected_page": 2,
        "expected_sources": ["WFH_Policy.pdf", "Leave_Policy_v2.pdf"],
        "expected_pages": [2, 1],
        "reference_answer": "test",
        "type": "cross-document",
    }
    wfh = SearchResult(
        chunk_id="wfh",
        content="WFH",
        source="WFH_Policy.pdf",
        page=2,
        score=1.0,
        rank=1,
    )
    leave = SearchResult(
        chunk_id="leave",
        content="Leave",
        source="Leave_Policy_v2.pdf",
        page=1,
        score=0.9,
        rank=2,
    )

    assert hit_pass([wfh, leave], item) == (True, 1)
    assert hit_pass([wfh], item) == (True, 1)
    assert not citation_pass([wfh], item)
    assert citation_pass([wfh, leave], item)


def test_heldout_dataset_is_balanced_and_covers_version_and_cross_document() -> None:
    from backend.evaluation.evaluate import HELDOUT_PATH

    heldout = load_dataset(HELDOUT_PATH, strict=False)
    original_questions = {item["question"] for item in load_dataset()}
    assert len(heldout) == 10
    assert sum(item["type"] == "out-of-scope" for item in heldout) == 5
    assert any(item["type"] == "version" for item in heldout)
    assert any(item["type"] == "cross-document" for item in heldout)
    assert not original_questions & {item["question"] for item in heldout}


# --- run_full_evaluation goes through the same pipeline as /ask (stub engine, no models) ---


class _StubEngine:
    """Engine stand-in: relevant text for leave questions, irrelevant text otherwise."""

    class settings:  # noqa: N801 - mimics engine.settings
        relevance_score_threshold = -5.65

    def search(self, query, mode="hybrid_rerank", filters=None, top_k=None, as_of_date=None):
        relevant = "leave" in query
        return [SearchResult(
            chunk_id="c1", content="Employees receive 24 annual leave days.", source="Leave_Policy_v2.pdf",
            page=1, score=3.0 if relevant else -11.0, rank=1, version="2.0", effective_date="2025-04-01",
        )]


class _Generator:
    def __init__(self, answer=None, error=None):
        self.answer, self.error = answer, error

    @staticmethod
    def build_prompt(query, chunks, **kwargs):
        return "prompt " * 10

    def generate(self, query, chunks):
        if self.error:
            raise self.error
        return self.answer


_DATASET = [
    {"question": "How many annual leave days do full-time employees receive?", "expected_source": "Leave_Policy_v2.pdf",
     "expected_page": 1, "reference_answer": "24", "type": "keyword"},
    {"question": "What is the capital of France?", "expected_source": None, "expected_page": None,
     "reference_answer": "refuse", "type": "out-of-scope"},
]


def test_full_evaluation_uses_pipeline_gate_and_checker(tmp_path) -> None:
    from backend.evaluation.evaluate import run_full_evaluation
    from backend.retrieval.policy_graph import PolicyGraph

    graph = PolicyGraph(tmp_path / "g.json")
    metrics = run_full_evaluation(_DATASET, _StubEngine(), graph, _Generator("It is 24 days."))["hybrid+rerank_full"]
    by_type = {q["type"]: q for q in metrics["questions"]}
    assert by_type["keyword"]["answer_correct"] is True and by_type["keyword"]["refused_by"] is None
    assert by_type["out-of-scope"]["refused_by"] == "gate" and by_type["out-of-scope"]["answer_correct"] is True
    assert metrics["refusal_accuracy"] == 1.0 and metrics["generation_errors"] == 0


def test_full_evaluation_counts_generation_errors_as_failures(tmp_path) -> None:
    from backend.evaluation.evaluate import run_full_evaluation
    from backend.generation.answer_generator import OllamaTimeoutError
    from backend.retrieval.policy_graph import PolicyGraph

    graph = PolicyGraph(tmp_path / "g.json")
    metrics = run_full_evaluation(
        _DATASET, _StubEngine(), graph, _Generator(error=OllamaTimeoutError("still generating"))
    )["hybrid+rerank_full"]
    leave = next(q for q in metrics["questions"] if q["type"] == "keyword")
    assert leave["errored"] is True and leave["answer_correct"] is False
    assert metrics["generation_errors"] == 1 and metrics["refusal_accuracy"] == 0.5


def test_full_evaluation_model_refusal_is_attributed_to_the_model(tmp_path) -> None:
    from backend.evaluation.evaluate import run_full_evaluation
    from backend.retrieval.policy_graph import PolicyGraph

    graph = PolicyGraph(tmp_path / "g.json")
    metrics = run_full_evaluation(
        _DATASET, _StubEngine(), graph, _Generator("I cannot answer based on internal documentation.")
    )["hybrid+rerank_full"]
    leave = next(q for q in metrics["questions"] if q["type"] == "keyword")
    assert leave["refused"] and leave["refused_by"] == "model" and leave["answer_correct"] is False
