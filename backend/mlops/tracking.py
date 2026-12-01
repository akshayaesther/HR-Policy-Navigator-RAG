"""Log evaluation runs to a local MLflow file store (no server, no network, ``mlruns/`` is gitignored).

Each run records the settings that shaped it (parameters) and the scores it produced (metrics), so two
runs can be compared side by side in ``mlflow ui``. Tracking is optional: if MLflow is missing or
disabled, ``log_evaluation_run`` returns None and the evaluation carries on.
"""

import logging
import re
from typing import Any, Dict, Optional

from backend.config import Settings

logger = logging.getLogger(__name__)

# Version label of the active answer prompt (CLEAR_CITATION_PROMPT, question placed last).
PROMPT_VERSION = "v6_clear_citation_question_last"
FINAL_TOP_K = 5  # chunks passed to the model by hybrid_rerank (the default of HybridSearchEngine.search)


def evaluation_params(settings: Settings, *, dataset: str, question_count: int, with_generation: bool) -> Dict[str, Any]:
    """The configuration of one evaluation run."""
    return {
        "prompt_version": PROMPT_VERSION,
        "question_last": True,
        "group_context_by_document": settings.group_context_by_document,
        "top_k": FINAL_TOP_K,
        "bm25_top_k": settings.bm25_top_k,
        "vector_top_k": settings.vector_top_k,
        "model": settings.ollama_model if with_generation else "none (retrieval-only)",
        "temperature": settings.ollama_temperature if with_generation else "none",
        "relevance_score_threshold": settings.relevance_score_threshold,
        "embedding_model": settings.embedding_model_name,
        "reranker_model": settings.reranker_model_name,
        "chunk_size": settings.chunk_size,
        "chunk_overlap": settings.chunk_overlap,
        "dataset": dataset,
        "question_count": question_count,
        "with_generation": with_generation,
    }


def _metric_name(text: str) -> str:
    """MLflow metric names allow letters, digits, ``_ - . : / space``; map the rest to words."""
    return re.sub(r"[^A-Za-z0-9_.\-]+", "_", text.replace("@", "_at_").replace("+", "_")).strip("_").lower()


def evaluation_metrics(retrieval: Optional[Dict], full: Optional[Dict] = None) -> Dict[str, float]:
    """Flatten the evaluation dictionaries into ``{name: number}`` (skipping None values)."""
    metrics: Dict[str, float] = {}
    for mode, values in (retrieval or {}).items():
        for key, value in values.items():
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                metrics[_metric_name(f"{mode}.{key}")] = float(value)
    for key, value in ((full or {}).get("hybrid+rerank_full") or {}).items():
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            metrics[_metric_name(f"full.{key}")] = float(value)
    return metrics


def log_evaluation_run(
    settings: Settings,
    params: Dict[str, Any],
    metrics: Dict[str, float],
    run_name: str,
) -> Optional[str]:
    """Create one MLflow run in the local store and return its run id (None if tracking is unavailable)."""
    if not settings.mlflow_enabled:
        return None
    try:
        import mlflow
    except ImportError:
        logger.warning("mlflow is not installed; skipping experiment tracking.")
        return None
    try:
        store = settings.get_resolved_mlflow_dir()
        store.mkdir(parents=True, exist_ok=True)
        mlflow.set_tracking_uri(store.resolve().as_uri())
        mlflow.set_experiment(settings.mlflow_experiment)
        with mlflow.start_run(run_name=run_name) as run:
            mlflow.log_params({key: str(value) for key, value in params.items()})
            mlflow.log_metrics(metrics)
            return run.info.run_id
    except Exception:  # tracking must never fail an evaluation
        logger.exception("MLflow logging failed")
        return None
