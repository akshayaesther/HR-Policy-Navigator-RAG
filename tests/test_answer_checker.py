"""Unit tests for the deterministic answer checker."""

import pytest

from backend.evaluation.answer_checker import check_answer, contains_fact, normalize


def test_normalize_handles_case_currency_separators_and_punctuation() -> None:
    assert normalize("The limit is $12,000.") == ["the", "limit", "is", "12000"]
    assert normalize("Accrues 2.0 days; 100% pay") == ["accrues", "2.0", "days", "100", "pay"]


@pytest.mark.parametrize(
    "answer,fact",
    [
        ("OfficeFirst (4+ days onsite)", "office-first"),
        ("Office-First and Hybrid", "office first"),
        ("employer contributes $1,500 per year", "1500"),
        ("The maximum is 9,000 dollars", "9000"),
        ("It is 24 (TWENTY-FOUR) days", "24"),
        ("Prior WRITTEN authorization is required", "written authorization|written approval"),
        ("Employees receive 2.0 days", "2.0"),
        ("not allowed without approval", "forbidden|not allowed|prohibited"),
    ],
)
def test_facts_found_despite_formatting(answer: str, fact: str) -> None:
    assert contains_fact(answer, fact)


@pytest.mark.parametrize(
    "answer,fact",
    [
        ("you get 18 days", "8"),          # digits need whole-token matches
        ("you get 2.50 days", "2.5"),
        ("costs $120,000", "12000"),
        ("allowed after approval", "forbidden"),
        ("the weighted average applies", "eight"),
        ("disposed of every Friday", "dispose"),   # list inflections as explicit alternatives
    ],
)
def test_facts_not_found_when_absent(answer: str, fact: str) -> None:
    assert not contains_fact(answer, fact)


def test_check_answer_requires_every_fact() -> None:
    assert check_answer("Office-First, Hybrid Flexible and Fully Remote", ["office-first", "hybrid", "remote"])
    assert not check_answer("Office-First and Hybrid", ["office-first", "hybrid", "remote"])


def test_mixed_refusal_and_answer_fails() -> None:
    answer = "Employees get 24 days. I cannot answer based on internal documentation."
    assert not check_answer(answer, ["24"])


def test_pure_refusal_and_empty_facts_fail() -> None:
    assert not check_answer("I cannot answer based on internal documentation.", ["24"])
    assert not check_answer("24 days", [])
