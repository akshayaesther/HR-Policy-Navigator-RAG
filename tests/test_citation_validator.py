"""Tests for the citation validator (cited documents and pages must be in the chunks sent)."""

from pathlib import Path

from backend.generation.answer_generator import AnswerGenerator
from backend.generation.citation_validator import DocumentRegistry, pdf_titles, validate_citations
from backend.models.search import SearchResult


def _chunk(source: str, page: int, text: str = "text", **metadata) -> SearchResult:
    return SearchResult(
        chunk_id=f"{source}-{page}", content=text, source=source, page=page, score=1.0, rank=1, metadata=metadata
    )


# Context sent to the model: v2 pages 2-3, WFH page 1. Leave_Policy_v1 and Benefits exist but were NOT sent.
CONTEXT = [_chunk("Leave_Policy_v2.pdf", 2), _chunk("Leave_Policy_v2.pdf", 3), _chunk("WFH_Policy.pdf", 1)]

REGISTRY = DocumentRegistry()
REGISTRY.register("Leave_Policy_v1.pdf", ["Enterprise Leave & Absence Policy", "POL-HR-LEAVE-001"])
REGISTRY.register("Leave_Policy_v2.pdf", ["Enterprise Leave & Absence Policy (Revised)", "POL-HR-LEAVE-002"])
REGISTRY.register("WFH_Policy.pdf", ["Flexible & Remote Work Policy (WFH)"])
REGISTRY.register("Benefits_Insurance_Policy.pdf", ["Employee Group Benefits & Healthcare Policy"])


def check(answer: str):
    return validate_citations(answer, CONTEXT, REGISTRY)


def test_file_name_citation_in_context_passes() -> None:
    result = check("24 days (Leave_Policy_v2.pdf, page 2, version 2.0) and remote rules (WFH_Policy.pdf, p. 1).")
    assert result.valid and result.problems == []
    assert result.cited_documents == ["leave_policy_v2.pdf", "wfh_policy.pdf"]


def test_title_citation_maps_to_the_same_document_and_page_check() -> None:
    answer = 'According to "Enterprise Leave & Absence Policy (Revised)" on Page 2, the entitlement is 24 days.'
    result = check(answer)
    assert result.valid and result.cited_documents == ["leave_policy_v2.pdf"]
    # the same title with a page the retrieved chunks do not contain for that document
    wrong = check("Document: Enterprise Leave & Absence Policy (Revised); Page: 1; Version: 2.0")
    assert not wrong.valid and wrong.invalid_pages == ["Enterprise Leave & Absence Policy (Revised) p.1"]


def test_title_of_a_document_that_was_not_sent_is_rejected() -> None:
    result = check("See the Employee Group Benefits & Healthcare Policy, page 1.")
    assert not result.valid
    assert result.invalid_documents == ["Employee Group Benefits & Healthcare Policy"]


def test_title_shared_by_two_versions_is_accepted_if_one_was_sent() -> None:
    # "Enterprise Leave & Absence Policy" is v1's title; only v2 was sent, but the longer alias wins first
    assert check("Enterprise Leave & Absence Policy (Revised), page 3").valid
    # bare title alone resolves only to v1, which was not sent
    assert not check("Enterprise Leave & Absence Policy, page 3").valid


def test_document_code_is_an_alias() -> None:
    assert check("POL-HR-LEAVE-002, page 2").valid
    assert not check("POL-HR-LEAVE-001, page 2").valid


def test_invented_document_is_rejected() -> None:
    by_file = check("Limit is $150 (Sample_Travel.pdf, page 2).")
    assert not by_file.valid and by_file.invalid_documents == ["Sample_Travel.pdf"]
    by_label = check("Document: Travel Expense Guide; Page: 2; Version: 1.0")
    assert not by_label.valid and by_label.invalid_documents == ["Travel Expense Guide"]
    quoted = check('According to the document "Holiday Calendar 2025" on page 2, ...')
    assert not quoted.valid and quoted.invalid_documents == ["Holiday Calendar 2025"]


def test_page_not_in_context_for_that_document_is_rejected() -> None:
    # page 1 exists in the context, but only for WFH_Policy.pdf
    result = check("See Leave_Policy_v2.pdf, page 1.")
    assert not result.valid and result.invalid_pages == ["Leave_Policy_v2.pdf p.1"]


def test_bare_page_must_exist_somewhere_in_context() -> None:
    assert check("As stated on page 3.").valid
    result = check("As stated on page 9.")
    assert not result.valid and result.invalid_pages == ["p.9"]


def test_page_lists_and_ranges_are_each_checked() -> None:
    assert check("Leave_Policy_v2.pdf, pages 2-3").valid
    assert check("Leave_Policy_v2.pdf, pages 2 and 3").valid
    assert check("Leave_Policy_v2.pdf, pages 2, 4").invalid_pages == ["Leave_Policy_v2.pdf p.4"]


def test_names_are_case_insensitive() -> None:
    assert check("(leave_policy_v2.pdf, Page: 2)").valid


def test_works_without_a_registry_using_the_sent_file_names_only() -> None:
    assert validate_citations("(Leave_Policy_v2.pdf, page 2)", CONTEXT).valid
    assert not validate_citations("(Sample_Travel.pdf, page 2)", CONTEXT).valid


def test_title_metadata_on_a_chunk_is_used() -> None:
    chunks = [_chunk("Handbook.pdf", 2, title="Employee Operations Handbook")]
    assert validate_citations("Employee Operations Handbook, page 2", chunks).valid


def test_refusal_and_uncited_answers_are_valid() -> None:
    assert check("I cannot answer based on internal documentation.").valid
    assert check("The answer is 24 days.").valid


def test_registry_reads_titles_from_real_pdfs() -> None:
    documents = Path(__file__).resolve().parents[1] / "backend" / "data" / "documents"
    titles = pdf_titles(documents / "Leave_Policy_v2.pdf")
    assert "Enterprise Leave & Absence Policy (Revised)" in titles and "POL-HR-LEAVE-002" in titles
    registry = DocumentRegistry.from_directory(documents)
    answer = 'Per "Enterprise Leave & Absence Policy (Revised)", Page: 2'
    assert validate_citations(answer, CONTEXT, registry).valid


def test_grouped_prompt_puts_each_document_under_one_label_and_keeps_question_last() -> None:
    chunks = [_chunk("A.pdf", 1, "a1"), _chunk("B.pdf", 4, "b4"), _chunk("A.pdf", 2, "a2")]
    prompt = AnswerGenerator.build_prompt("Q?", chunks, group_by_document=True)
    assert prompt.count("=== Source") == 2
    assert prompt.index("=== Source 1: A.pdf ===") < prompt.index("a1") < prompt.index("a2")
    assert prompt.index("a2") < prompt.index("=== Source 2: B.pdf ===") < prompt.index("b4")
    assert prompt.rstrip().endswith("Answer:") and prompt.index("b4") < prompt.index("Q?")
    assert "=== Source" not in AnswerGenerator.build_prompt("Q?", chunks)
