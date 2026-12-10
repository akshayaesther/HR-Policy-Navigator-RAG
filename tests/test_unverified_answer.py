"""An answer with a factual claim and no valid citation is flagged; refusals never are."""

from pathlib import Path

import pytest

from backend.generation.answer_generator import REFUSAL_RESPONSE
from backend.generation.citation_validator import DocumentRegistry, validate_citations
from backend.generation.claims import has_factual_claim
from backend.models.api import AskRequest
from backend.models.search import SearchResult
from backend.pipeline import run_ask_pipeline
from backend.retrieval.policy_graph import PolicyGraph


def _chunk() -> SearchResult:
    return SearchResult(
        chunk_id="c1", content="Employees receive 24 annual leave days.", source="Leave_Policy_v2.pdf",
        page=1, category="hr_policy", section="Leave", chunk_type="text", extraction_method="native",
        score=5.0, rank=1, doc_id="leave_policy", version="2.0", effective_date="2025-04-01",
    )


def _ask(reply: str, tmp_path, score: float = 5.0):
    class Generator:
        def generate(self, query, chunks):
            return reply

    chunk = _chunk()
    chunk.score = score
    return run_ask_pipeline(
        AskRequest(query="How many leave days?"), search_fn=lambda **_: [chunk],
        generator_factory=Generator, threshold=-5.65, graph=PolicyGraph(tmp_path / "g.json"),
    ).response


@pytest.mark.parametrize(
    "reply",
    [
        "Employees receive 24 days.",                              # no citation
        "Employees receive 24 days (Travel_Policy.pdf, page 1).",  # invented document
        "Employees receive 24 days (Leave_Policy_v2.pdf, page 9).",  # page not in context
        "Employees receive 24 days (page 1).",                     # page without a document
        "Yes.",
    ],
)
def test_claim_without_a_valid_citation_is_unverified(reply: str, tmp_path) -> None:
    response = _ask(reply, tmp_path)
    assert response.unverified is True and response.refused is False


@pytest.mark.parametrize(
    "reply",
    [
        "Employees receive 24 days (Leave_Policy_v2.pdf, page 1).",
        "Per Leave_Policy_v2.pdf, employees receive 24 days.",
        "24 days (Leave_Policy_v2.pdf, page 1). Also see Travel_Policy.pdf.",  # one valid is enough
        "Could you tell me which year you mean?",                              # no claim
    ],
)
def test_cited_or_claimless_answer_is_not_flagged(reply: str, tmp_path) -> None:
    assert _ask(reply, tmp_path).unverified is False


@pytest.mark.parametrize(
    "reply,score",
    [
        (REFUSAL_RESPONSE, 5.0),                                    # model refusal
        (f"{REFUSAL_RESPONSE}\n\nNothing covers 24 days.", 5.0),    # mixed refusal
        ("never used", -11.0),                                      # gate refusal
    ],
)
def test_refusals_are_unchanged(reply: str, score: float, tmp_path) -> None:
    response = _ask(reply, tmp_path, score)
    assert response.refused and response.answer == REFUSAL_RESPONSE and response.unverified is False


def test_claim_detection() -> None:
    assert has_factual_claim("The maximum class is Economy.")
    assert has_factual_claim("Please note employees get 24 days.")
    assert not has_factual_claim("Let me know if that helps.")
    assert not has_factual_claim("")


SHORT_NAME_REPLIES = [
    ("Code_of_Conduct.pdf", "This is stated in Section 3.2 of the Code of Conduct document, version 3.0."),
    ("Code_of_Conduct.pdf", "According to the Code of Conduct, it is forbidden without authorization."),
    ("Leave_Policy_v2.pdf", "Under the Leave Policy, employees receive 24 days."),
]


@pytest.mark.parametrize("source,reply", SHORT_NAME_REPLIES)
def test_short_document_name_counts_as_a_citation(source: str, reply: str) -> None:
    chunk = _chunk()
    chunk.source = source
    check = validate_citations(reply, [chunk])
    assert check.has_valid_citation and check.cited_documents == [source.lower()] and check.valid


def test_short_name_from_the_title_of_a_real_document() -> None:
    registry = DocumentRegistry.from_directory(Path("backend/data/documents"))
    chunk = _chunk()
    chunk.source = "WFH_Policy.pdf"
    check = validate_citations("The Flexible and Remote Work Policy sets core hours.", [chunk], registry)
    assert check.cited_documents == ["wfh_policy.pdf"]


@pytest.mark.parametrize(
    "reply",
    [
        "Check the code of conduct, you get 24 days.",       # ordinary lower-case words
        "The Code of Conduct says 24 days.",                 # that document was not in the context
        "The Leave Policy document, page 9, gives 24 days.",  # wrong page
    ],
)
def test_short_name_does_not_clear_the_flag_wrongly(reply: str, tmp_path) -> None:
    assert _ask(reply, tmp_path).unverified is True
