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
