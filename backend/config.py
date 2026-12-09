"""Application configuration module.

Loads all system settings, model parameters, retrieval thresholds,
and path definitions from environment variables or .env file.
"""

from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration parameters for the HR Policy Navigator RAG system."""

    # Server Configuration
    app_name: str = "Enterprise HR & Policy Navigator"
    app_env: str = "development"
    debug: bool = True
    host: str = "127.0.0.1"
    port: int = 8000
    # Browser origins allowed to call the API (the Vite dev server only). JSON list in .env.
    cors_allow_origins: List[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # Paths
    base_dir: Path = Path(__file__).resolve().parent.parent
    documents_dir: Path = Path("backend/data/documents")
    results_dir: Path = Path("results")  # saved evaluation JSON, read-only for GET /quality
    vectorstore_dir: Path = Path("backend/data/vectorstore")

    # Ingestion & Chunking
    chunk_size: int = 500
    chunk_overlap: int = 50

    # Embedding Configuration
    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_device: str = "cpu"

    # ChromaDB Vector Store
    chroma_collection_name: str = "hr_policy_navigator"

    # Hybrid Search & Reranking
    bm25_top_k: int = 10
    vector_top_k: int = 10
    reranker_model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    # Raw cross-encoder logit (not a probability); refuse when the best score is below it.
    relevance_score_threshold: float = -5.65
    graph_expanded_chunk_cap: int = 6

    # Generation (Ollama)
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b-instruct"
    ollama_temperature: float = 0.0
    # The only models /ask may select with its "model_choice" option (Accurate / Fast switch in the UI).
    ollama_accurate_model: str = "qwen2.5:7b-instruct"
    ollama_fast_model: str = "qwen2.5:3b-instruct"
    # Gather each document's chunks under one "=== Source N: file ===" label in the prompt (see docs).
    group_context_by_document: bool = False
    # CPU-only 7B generation of a 5-chunk answer measured ~90 s on the dev laptop, so 60 s
    # timed out on normal questions. 300 s leaves ~3x headroom; a timeout is reported as
    # "still generating, try again", not as "Ollama unavailable".
    ollama_request_timeout: float = 300.0

    # MLOps: request log, index fingerprint, experiment tracking, CI quality gate
    ask_log_path: Path = Path("logs/ask_requests.jsonl")  # one JSON object per /ask call (gitignored)
    auto_rebuild_index: bool = True  # rebuild the index at startup when its stored config differs
    mlflow_enabled: bool = True
    mlflow_dir: Path = Path("mlruns")  # local file store (gitignored)
    mlflow_experiment: str = "hr-policy-evaluation"
    # CI fails when hybrid+rerank retrieval-only evaluation drops below these (baseline 1.00 / 0.9333,
    # results/retrieval_only.json, with margin for small cross-platform embedding differences).
    ci_min_hit_at_5: float = 0.92
    ci_min_mrr: float = 0.85

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    def get_resolved_documents_dir(self) -> Path:
        """Return absolute path to documents directory."""
        if self.documents_dir.is_absolute():
            return self.documents_dir
        return self.base_dir / self.documents_dir

    def get_resolved_results_dir(self) -> Path:
        """Return absolute path to the saved evaluation results folder."""
        return self.results_dir if self.results_dir.is_absolute() else self.base_dir / self.results_dir

    def get_resolved_ask_log_path(self) -> Path:
        """Return absolute path to the /ask request log."""
        return self.ask_log_path if self.ask_log_path.is_absolute() else self.base_dir / self.ask_log_path

    def get_resolved_mlflow_dir(self) -> Path:
        """Return absolute path to the local MLflow file store."""
        return self.mlflow_dir if self.mlflow_dir.is_absolute() else self.base_dir / self.mlflow_dir

    def get_resolved_vectorstore_dir(self) -> Path:
        """Return absolute path to vectorstore directory."""
        if self.vectorstore_dir.is_absolute():
            return self.vectorstore_dir
        return self.base_dir / self.vectorstore_dir


@lru_cache()
def get_settings() -> Settings:
    """Return cached singleton instance of system settings."""
    return Settings()
