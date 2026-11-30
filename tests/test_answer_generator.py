"""Tests for Ollama HTTP answer generation."""

from pathlib import Path
from typing import Any

import httpx
import pytest

from backend.config import Settings
from backend.generation.answer_generator import AnswerGenerator, REFUSAL_RESPONSE
from backend.models.search import SearchResult


def test_generator_sends_model_and_cited_context_to_ollama(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Ollama receives the configured model and policy evidence with citation metadata."""
    settings = Settings(
        base_dir=Path("."),
        ollama_base_url="http://localhost:11434/",
        ollama_model="test-policy-model",
        ollama_temperature=0.2,
    )
    request_data: dict[str, Any] = {}

    def fake_post(url: str, json: dict[str, Any], timeout: float) -> httpx.Response:
        request_data.update(url=url, body=json, timeout=timeout)
        return httpx.Response(
            200,
            json={"response": "The policy grants 20 days [Leave.pdf, p. 2]."},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", fake_post)
    chunk = SearchResult(
        chunk_id="leave-1",
        content="Full-time employees receive 20 paid annual leave days.",
        source="Leave.pdf",
        page=2,
        category="hr_policy",
        section="Annual Leave",
        score=0.8,
        rank=1,
        doc_id="leave_policy",
        version="2.0",
        effective_date="2025-04-01",
        metadata={},
    )

    answer = AnswerGenerator(settings).generate("How many leave days?", [chunk])

    assert answer == "The policy grants 20 days [Leave.pdf, p. 2]."
    assert request_data["url"] == "http://localhost:11434/api/generate"
    assert request_data["body"]["model"] == "test-policy-model"
    assert request_data["body"]["stream"] is False
    assert REFUSAL_RESPONSE in request_data["body"]["system"]
    assert (
        "Document: Leave.pdf; Page: 2; Section: Annual Leave; "
        "Version: 2.0; Effective date: 2025-04-01"
    ) in request_data["body"]["prompt"]


def _chunk() -> SearchResult:
    return SearchResult(chunk_id="c", content="text", source="Leave.pdf", page=1, score=1.0, rank=1)


def test_timeout_is_reported_as_still_generating_not_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from backend.generation.answer_generator import OllamaTimeoutError, OllamaUnavailableError

    def slow_post(url: str, **kwargs: Any) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    monkeypatch.setattr(httpx, "post", slow_post)
    with pytest.raises(OllamaTimeoutError, match="still generating") as caught:
        AnswerGenerator(Settings(base_dir=Path("."))).generate("q", [_chunk()])
    assert not isinstance(caught.value, OllamaUnavailableError)


def test_connection_error_is_still_reported_as_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from backend.generation.answer_generator import OllamaUnavailableError

    def refused_post(url: str, **kwargs: Any) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(httpx, "post", refused_post)
    with pytest.raises(OllamaUnavailableError, match="unavailable"):
        AnswerGenerator(Settings(base_dir=Path("."))).generate("q", [_chunk()])


def test_default_timeout_is_realistic_for_cpu_generation() -> None:
    assert Settings(_env_file=None).ollama_request_timeout >= 180


def test_default_prompt_is_the_tuned_variant_with_the_exact_refusal_sentence() -> None:
    from backend.generation.answer_generator import SYSTEM_PROMPT
    from backend.generation.prompts import CLEAR_CITATION_PROMPT

    assert SYSTEM_PROMPT == CLEAR_CITATION_PROMPT
    assert REFUSAL_RESPONSE in SYSTEM_PROMPT
    assert "whenever it contains the relevant information" in SYSTEM_PROMPT
    assert "never\ntogether with an answer" in SYSTEM_PROMPT
    assert "Sample_Travel" not in SYSTEM_PROMPT  # no fictional examples that can leak into citations


def test_default_prompt_puts_the_question_after_the_context() -> None:
    prompt = AnswerGenerator.build_prompt("How many days?", [_chunk()])
    assert prompt.index("Supplied policy context") < prompt.index("How many days?")
    assert prompt.rstrip().endswith("Answer:")
    legacy = AnswerGenerator.build_prompt("How many days?", [_chunk()], question_last=False)
    assert legacy.startswith("Question:")


def test_prompt_variants_registry_matches_documented_names() -> None:
    from backend.generation.prompts import PROMPT_VARIANTS

    assert {"baseline", "v1_clear", "v2_clear_citation", "v3_clear_examples"} <= set(PROMPT_VARIANTS)
