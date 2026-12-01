"""The "Policy version(s) used" footer lists only documents the answer cited and the validator accepted."""

from backend.models.api import AskRequest
from backend.models.search import SearchResult
from backend.pipeline import run_ask_pipeline
from backend.retrieval.policy_graph import PolicyGraph


def _results():
    def chunk(source, page, version, rank):
        return SearchResult(chunk_id=f"{source}{page}", content="text", source=source, page=page, score=3.0,
                            rank=rank, version=version, effective_date="2025-04-01")

    return [chunk("Leave_Policy_v2.pdf", 1, "2.0", 1), chunk("Benefits_Insurance_Policy.pdf", 1, "2.1", 2),
            chunk("Code_of_Conduct.pdf", 3, "3.0", 3)]


class _Generator:
    def __init__(self, reply):
        self.reply = reply

    def generate(self, query, chunks):
        return self.reply


def _answer(reply, tmp_path):
    return run_ask_pipeline(
        AskRequest(query="q"), search_fn=lambda **kw: _results(), generator_factory=lambda: _Generator(reply),
        threshold=-5.65, graph=PolicyGraph(tmp_path / "g.json"),
    ).response


def test_footer_lists_only_the_cited_document(tmp_path) -> None:
    response = _answer("24 days (Leave_Policy_v2.pdf, page 1).", tmp_path)
    footer = response.answer.split("Policy version(s) used:")[1]
    assert "Leave_Policy_v2.pdf, version 2.0" in footer
    assert "Benefits_Insurance_Policy.pdf" not in footer and "Code_of_Conduct.pdf" not in footer
    assert len(response.citations) == 3  # the retrieved sources are still listed as citations


def test_footer_omits_documents_that_fail_validation_or_are_not_cited(tmp_path) -> None:
    invented = _answer("See Sample_Travel.pdf, page 2.", tmp_path)
    assert "Policy version(s) used" not in invented.answer
    assert invented.unverified_citations
    uncited = _answer("The answer is 24 days.", tmp_path)
    assert "Policy version(s) used" not in uncited.answer


def test_footer_with_two_cited_documents_lists_both(tmp_path) -> None:
    response = _answer("(Leave_Policy_v2.pdf, page 1) and (Code_of_Conduct.pdf, page 3).", tmp_path)
    footer = response.answer.split("Policy version(s) used:")[1]
    assert "Leave_Policy_v2.pdf" in footer and "Code_of_Conduct.pdf" in footer and "Benefits" not in footer
