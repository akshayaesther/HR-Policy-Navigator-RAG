"""One rule for replies that contain the refusal sentence, used by /ask, the evaluation and the checker."""

from backend.evaluation.answer_checker import check_answer
from backend.evaluation.evaluate import run_full_evaluation
from backend.generation.prompts import REFUSAL_RESPONSE, is_mixed_refusal, is_refusal
from backend.models.api import AskRequest
from backend.models.search import SearchResult
from backend.pipeline import run_ask_pipeline
from backend.retrieval.policy_graph import PolicyGraph

MIXED = (
    f"{REFUSAL_RESPONSE}\nThe provided policies do not explicitly say whether remote days reduce leave "
    "(Leave_Policy_v2.pdf, page 1)."
)


def _results():
    return [
        SearchResult(chunk_id="a", content="Leave text.", source="Leave_Policy_v2.pdf", page=1, score=3.0, rank=1, version="2.0"),
        SearchResult(chunk_id="b", content="Remote text.", source="WFH_Policy.pdf", page=2, score=2.0, rank=2, version="1.2"),
    ]


class _Generator:
    def __init__(self, reply):
        self.reply = reply

    def generate(self, query, chunks):
        return self.reply

    @staticmethod
    def build_prompt(query, chunks, **kwargs):
        return "prompt"


def _ask(reply, tmp_path):
    return run_ask_pipeline(
        AskRequest(query="Do remote days reduce leave?"),
        search_fn=lambda **kw: _results(), generator_factory=lambda: _Generator(reply),
        threshold=-5.65, graph=PolicyGraph(tmp_path / "g.json"),
    )


def test_rule_helpers() -> None:
    assert is_refusal(REFUSAL_RESPONSE) and not is_mixed_refusal(REFUSAL_RESPONSE)
    assert is_refusal(MIXED) and is_mixed_refusal(MIXED)
    assert not is_refusal("The answer is 24 days.") and not is_mixed_refusal("The answer is 24 days.")


def test_ask_reports_mixed_reply_as_refused_with_sources(tmp_path) -> None:
    outcome = _ask(MIXED, tmp_path)
    response = outcome.response
    assert response.refused is True and outcome.mixed_refusal is True
    assert response.answer == REFUSAL_RESPONSE  # exact sentence, the explanation is not presented as an answer
    assert {c.document for c in response.citations} == {"Leave_Policy_v2.pdf", "WFH_Policy.pdf"}
    assert response.citations[0].document == "Leave_Policy_v2.pdf"  # the document the model cited comes first
    assert len(response.retrieved_chunks) == 2
    assert "Policy version(s) used" not in response.answer
    assert outcome.raw_reply == MIXED  # kept for the evaluation record


def test_exact_refusal_and_normal_answer_are_unchanged(tmp_path) -> None:
    exact = _ask(REFUSAL_RESPONSE, tmp_path)
    assert exact.response.refused and not exact.mixed_refusal and exact.response.citations == []
    answered = _ask("24 days (Leave_Policy_v2.pdf, page 1).", tmp_path)
    assert not answered.response.refused and answered.response.citations
    assert "Policy version(s) used" in answered.response.answer


def test_evaluation_counts_mixed_reply_as_a_refusal(tmp_path) -> None:
    class Engine:
        class settings:  # noqa: N801
            relevance_score_threshold = -5.65

        def search(self, query, mode="hybrid_rerank", filters=None, top_k=None, as_of_date=None):
            return _results()

    dataset = [
        {"question": "In scope?", "expected_source": "Leave_Policy_v2.pdf", "expected_page": 1,
         "reference_answer": "x", "type": "keyword"},
        {"question": "Out of scope?", "expected_source": None, "expected_page": None,
         "reference_answer": REFUSAL_RESPONSE, "type": "out-of-scope"},
    ]
    metrics = run_full_evaluation(dataset, Engine(), PolicyGraph(tmp_path / "g.json"), _Generator(MIXED))["hybrid+rerank_full"]
    in_scope, out_of_scope = metrics["questions"]
    # in-scope: refused -> wrong; out-of-scope: refused (mixed) -> right
    assert in_scope["refused"] and in_scope["mixed_refusal"] and in_scope["answer_correct"] is False
    assert out_of_scope["refused"] and out_of_scope["mixed_refusal"] and out_of_scope["answer_correct"] is True
    assert out_of_scope["raw_model_reply"] == MIXED and out_of_scope["answer"] == REFUSAL_RESPONSE
    assert metrics["refusal_accuracy"] == 0.5


def test_checker_agrees_with_the_rule() -> None:
    assert check_answer(MIXED, ["24"]) is False
    assert check_answer(REFUSAL_RESPONSE.lower(), ["24"]) is False
