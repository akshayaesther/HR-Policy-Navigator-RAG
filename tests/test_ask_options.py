"""/ask options used by the frontend: mixed_refusal flag and the accurate/fast model choice."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import backend.main as main_module
from backend.config import Settings
from backend.generation.prompts import REFUSAL_RESPONSE
from backend.models.search import SearchResult


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    settings = Settings(
        base_dir=tmp_path, documents_dir=Path("documents"), vectorstore_dir=Path("vectorstore"),
        relevance_score_threshold=0.1, ollama_model="qwen2.5:7b-instruct",
    )
    monkeypatch.setattr(main_module, "get_settings", lambda: settings)
    monkeypatch.setattr(
        main_module, "hybrid_search",
        lambda **kw: [SearchResult(
            chunk_id="c1", content="Employees receive 20 leave days.", source="Leave_Policy.pdf", page=2,
            section="Annual Leave", score=0.8, rank=1, doc_id="leave", version="1.0",
        )],
    )
    return TestClient(main_module.app)


class Reply:
    def __init__(self, text: str, seen: list | None = None, model: str | None = None) -> None:
        self.text, self.seen, self.model = text, seen, model

    def generate(self, query, chunks):
        if self.seen is not None:
            self.seen.append(self.model)
        return self.text


def ask(client: TestClient, **extra):
    return client.post("/ask", json={"query": "How many leave days?", **extra})


def test_mixed_refusal_is_flagged_and_keeps_related_sources(client, monkeypatch) -> None:
    mixed = f"{REFUSAL_RESPONSE}\nThe policy mentions leave but not this case (Leave_Policy.pdf, page 2)."
    monkeypatch.setattr(main_module, "get_answer_generator", lambda: Reply(mixed))
    data = ask(client).json()
    assert data["refused"] is True
    assert data["mixed_refusal"] is True
    assert data["answer"] == REFUSAL_RESPONSE
    assert data["citations"]  # related sources stay readable


def test_plain_refusal_and_normal_answer_are_not_mixed(client, monkeypatch) -> None:
    monkeypatch.setattr(main_module, "get_answer_generator", lambda: Reply(REFUSAL_RESPONSE))
    plain = ask(client).json()
    assert (plain["refused"], plain["mixed_refusal"], plain["citations"]) == (True, False, [])

    monkeypatch.setattr(main_module, "get_answer_generator", lambda: Reply("20 days (Leave_Policy.pdf, page 2)."))
    normal = ask(client).json()
    assert (normal["refused"], normal["mixed_refusal"]) == (False, False)


def test_gate_refusal_is_not_mixed(client, monkeypatch) -> None:
    monkeypatch.setattr(main_module, "hybrid_search", lambda **kw: [])
    monkeypatch.setattr(main_module, "get_answer_generator", lambda: pytest.fail("LLM must not be called"))
    data = ask(client).json()
    assert data["refused"] is True and data["mixed_refusal"] is False and data["model"] is None


@pytest.mark.parametrize(
    ("choice", "expected"),
    [("accurate", "qwen2.5:7b-instruct"), ("fast", "qwen2.5:3b-instruct")],
)
def test_model_choice_selects_the_allowed_model(client, monkeypatch, choice, expected) -> None:
    seen: list = []
    monkeypatch.setattr(
        main_module, "get_answer_generator", lambda model=None: Reply("20 days (Leave_Policy.pdf, page 2).", seen, model)
    )
    data = ask(client, model_choice=choice).json()
    assert seen == [expected]
    assert data["model"] == expected


def test_default_model_is_unchanged_without_a_choice(client, monkeypatch) -> None:
    # A zero-argument factory proves the default path does not pass any model override.
    monkeypatch.setattr(main_module, "get_answer_generator", lambda: Reply("20 days (Leave_Policy.pdf, page 2)."))
    data = ask(client).json()
    assert data["model"] == "qwen2.5:7b-instruct"


def test_model_choice_rejects_anything_outside_the_allowed_list(client, monkeypatch) -> None:
    monkeypatch.setattr(main_module, "get_answer_generator", lambda *a, **k: pytest.fail("must not generate"))
    assert ask(client, model_choice="llama3:70b").status_code == 422
    assert ask(client, model_choice="qwen2.5:3b-instruct").status_code == 422


def test_get_answer_generator_only_overrides_when_asked(monkeypatch) -> None:
    settings = Settings(ollama_model="qwen2.5:7b-instruct")
    monkeypatch.setattr(main_module, "get_settings", lambda: settings)
    assert main_module.get_answer_generator().settings.ollama_model == "qwen2.5:7b-instruct"
    assert main_module.get_answer_generator("qwen2.5:3b-instruct").settings.ollama_model == "qwen2.5:3b-instruct"
    assert settings.ollama_model == "qwen2.5:7b-instruct"  # the shared settings object is not mutated


def test_response_lists_the_documents_the_answer_cited(client, monkeypatch) -> None:
    monkeypatch.setattr(main_module, "get_answer_generator", lambda: Reply("20 days (Leave_Policy.pdf, page 2)."))
    assert ask(client).json()["cited_documents"] == ["leave_policy.pdf"]


def test_cited_documents_is_empty_without_a_valid_citation(client, monkeypatch) -> None:
    monkeypatch.setattr(main_module, "get_answer_generator", lambda: Reply("Employees get 20 days."))
    data = ask(client).json()
    assert data["refused"] is False and data["cited_documents"] == []
    monkeypatch.setattr(main_module, "get_answer_generator", lambda: Reply(REFUSAL_RESPONSE))
    assert ask(client).json()["cited_documents"] == []
