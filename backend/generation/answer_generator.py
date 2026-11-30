"""Grounded answer generation through the local Ollama HTTP API."""

from typing import List, Optional

import httpx

from backend.config import Settings, get_settings
from backend.generation.prompts import CLEAR_CITATION_PROMPT, REFUSAL_RESPONSE
from backend.models.search import SearchResult


# Active prompt: the "v6" variant from scripts/prompt_experiment.py (clear answer-or-refuse rule,
# citations that do not demand metadata a document lacks, question placed after the context).
# On the 9 originally refused questions it answers 6 (baseline: 0), and all 10 out-of-scope
# questions are still refused with the retrieval gate off. See docs/prompt_and_latency.md.
SYSTEM_PROMPT = CLEAR_CITATION_PROMPT


class OllamaUnavailableError(RuntimeError):
    """Raised when the configured Ollama service cannot be reached."""


class OllamaTimeoutError(RuntimeError):
    """Raised when Ollama is reachable but has not finished generating in time."""


class OllamaResponseError(RuntimeError):
    """Raised when Ollama returns an unsuccessful or unusable response."""


class AnswerGenerator:
    """Generate evidence-grounded answers from retrieved policy chunks."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        system_prompt: Optional[str] = None,
        options: Optional[dict] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.system_prompt = system_prompt or SYSTEM_PROMPT
        self.options = options or {}

    @staticmethod
    def build_prompt(query: str, chunks: List[SearchResult], question_last: bool = True) -> str:
        """Format the question and cited context exactly as sent to Ollama."""
        context = "\n\n".join(
            (
                f"[Document: {chunk.source}; Page: {chunk.page}; "
                f"Section: {chunk.section}; Version: {chunk.version or 'unknown'}; "
                f"Effective date: {chunk.effective_date or 'unknown'}]\n{chunk.content}"
            )
            for chunk in chunks
        )
        if question_last:
            return f"Supplied policy context:\n{context}\n\nQuestion:\n{query}\n\nAnswer:"
        return f"Question:\n{query}\n\nSupplied policy context:\n{context}"

    def generate(self, query: str, chunks: List[SearchResult]) -> str:
        """Call Ollama's non-streaming generate endpoint with cited context."""
        prompt = self.build_prompt(query, chunks)
        endpoint = f"{self.settings.ollama_base_url.rstrip('/')}/api/generate"

        try:
            response = httpx.post(
                endpoint,
                json={
                    "model": self.settings.ollama_model,
                    "system": self.system_prompt,
                    "prompt": prompt,
                    "stream": False,
                    "options": {"temperature": self.settings.ollama_temperature, **self.options},
                },
                timeout=self.settings.ollama_request_timeout,
            )
        except httpx.TimeoutException as exc:
            raise OllamaTimeoutError(
                "The model is still generating the answer. Please try again in a moment "
                f"(no answer within {self.settings.ollama_request_timeout:.0f} s)."
            ) from exc
        except httpx.RequestError as exc:
            raise OllamaUnavailableError(
                "Ollama is unavailable. Start Ollama and verify it is listening at "
                f"{self.settings.ollama_base_url}."
            ) from exc

        if response.status_code == 503:
            raise OllamaUnavailableError(
                "Ollama is unavailable. Start Ollama and verify it is listening at "
                f"{self.settings.ollama_base_url}."
            )
        try:
            response.raise_for_status()
            answer = response.json()["response"]
        except httpx.HTTPStatusError as exc:
            raise OllamaResponseError(
                f"Ollama returned HTTP {exc.response.status_code}."
            ) from exc
        except (ValueError, KeyError, TypeError) as exc:
            raise OllamaResponseError("Ollama returned an invalid response.") from exc

        if not isinstance(answer, str) or not answer.strip():
            raise OllamaResponseError("Ollama returned an empty answer.")
        return answer.strip()
