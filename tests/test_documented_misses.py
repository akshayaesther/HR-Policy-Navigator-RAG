"""The three documented evaluation misses, end to end, as strict expected failures.

Each test builds the real index from the sample PDFs in a temporary folder and runs the real
pipeline (OCR, retrieval, reranker, graph, gate, citations). No language model is called: the
generator replays the reply stored from the saved 7B evaluation.

Only the desired behaviour is expected to fail. A broken precondition calls ``pytest.fail``,
which ``raises=AssertionError`` does not cover, so it is reported as a real failure.

Note for the two cross-policy tests: the reply is replayed, so a new prompt or model cannot
turn them green. After such a change, re-record the reply from a real run.
"""

import json
from pathlib import Path

import pytest

from backend.evaluation.answer_checker import check_answer
from backend.evaluation.answer_rules import ANSWER_RULES
from backend.evaluation.evaluate import KEY_FACTS, build_temp_retriever
from backend.models.api import AskRequest
from backend.pipeline import run_ask_pipeline

STORED = json.loads(
    (Path(__file__).parent / "fixtures" / "documented_misses.json").read_text(encoding="utf-8")
)["replies"]

WFH_LEAVE = "Do work-from-home days reduce annual leave balance?"
PRE_APPROVED = "Which policy governs pre-approved leave during scheduled remote days?"
SCANNED = "What notice is visible in the scanned employee notice?"


class _Replay:
    def __init__(self, reply: str) -> None:
        self.reply = reply

    def generate(self, query, chunks) -> str:
        return self.reply


@pytest.fixture(scope="module")
def index(tmp_path_factory):
    return build_temp_retriever(tmp_path_factory.mktemp("documented_misses"))


def _ask(index, question: str, reply: str):
    engine, graph = index
    return run_ask_pipeline(
        AskRequest(query=question), search_fn=engine.search,
        generator_factory=lambda: _Replay(reply),
        threshold=engine.settings.relevance_score_threshold, graph=graph,
    )


def _require(condition: bool, message: str) -> None:
    if not condition:
        pytest.fail(f"precondition changed: {message}")


def _assert_answers_both_policies(index, question: str) -> None:
    outcome = _ask(index, question, STORED[question])
    pages = {(r.source, r.page) for r in outcome.results}
    _require(not outcome.decision.refuse, "the relevance gate now refuses this question")
    _require(("WFH_Policy.pdf", 2) in pages, "WFH_Policy.pdf page 2 is no longer retrieved")
    _require(("Leave_Policy_v2.pdf", 1) in pages, "Leave_Policy_v2.pdf page 1 is no longer retrieved")

    assert not outcome.response.refused, "refused although both documents were retrieved"
    assert check_answer(outcome.response.answer, KEY_FACTS[question], ANSWER_RULES.get(question))


@pytest.mark.xfail(
    strict=True, raises=AssertionError,
    reason="Model refusal: both policies are retrieved and the WFH override is in the context, but "
           "the 7B model replies with the refusal sentence plus 'no specific information'.",
)
def test_wfh_days_and_annual_leave_balance(index) -> None:
    _assert_answers_both_policies(index, WFH_LEAVE)


@pytest.mark.xfail(
    strict=True, raises=AssertionError,
    reason="Model refusal: both policies are retrieved and the model even mentions the HRIS filing "
           "rule, but it still replies with the refusal sentence.",
)
def test_policy_for_pre_approved_leave_on_remote_days(index) -> None:
    _assert_answers_both_policies(index, PRE_APPROVED)


@pytest.mark.xfail(
    strict=True, raises=AssertionError,
    reason="Gate refusal: RapidOCR loses most word spaces on the scanned page, so the merged words "
           "score below the reranker threshold and the model is never called.",
)
def test_scanned_notice_is_answered(index) -> None:
    outcome = _ask(index, SCANNED, "The scanned notice announces an emergency closure (Scanned_Notice.pdf, page 1).")
    _require(any(r.source == "Scanned_Notice.pdf" for r in outcome.results), "the scan is no longer retrieved")

    assert not outcome.decision.refuse, f"gate refused, best score {outcome.decision.best_score}"
    assert check_answer(outcome.response.answer, KEY_FACTS[SCANNED])
