"""Read-only summary of the saved evaluation JSON for GET /quality.

Only numbers that already exist in ``results/*.json`` are returned (never recomputed or rounded
differently). A missing or unreadable file gives ``None`` for that part instead of an error.
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

# (dataset key, label, retrieval-only file, full-pipeline file)
DATASETS = [
    ("original_30", "Original 30 questions", "retrieval_only.json", "full.json"),
    ("heldout_10", "Held-out 10 questions", "heldout_retrieval_only.json", "heldout_full.json"),
]
MODE_ORDER = ["dense-only", "BM25-only", "hybrid", "hybrid+rerank"]
FULL_KEY = "hybrid+rerank_full"
NOTE = (
    "Small test sets: 30 original questions (the prompt and refusal threshold were tuned on these) and 10 "
    "held-out questions that were only used for validation. One question moves a score by 3 to 10 points, "
    "so treat differences of a single question as noise."
)


def _load(path: Path) -> Optional[Dict[str, Any]]:
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("metrics")
    except (OSError, ValueError, AttributeError):
        return None


def _retrieval_rows(metrics: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not metrics:
        return []
    rows = []
    for mode in MODE_ORDER:
        values = metrics.get(mode)
        if values:
            rows.append({
                "mode": mode,
                "hit_at_5": values.get("hit@5"),
                "mrr": values.get("mrr"),
                "gate_refusal_accuracy": values.get("refusal_accuracy"),  # only hybrid+rerank applies the gate
            })
    return rows


def _full_row(metrics: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    values = (metrics or {}).get(FULL_KEY)
    if not values:
        return None
    return {
        "refusal_accuracy": values.get("refusal_accuracy"),
        "answer_correctness": values.get("answer_correctness"),
        "generation_errors": values.get("generation_errors"),
        "average_latency_ms": values.get("average_latency_ms"),
    }


def _question_count(*metric_sets: Optional[Dict[str, Any]]) -> Optional[int]:
    for metrics in metric_sets:
        for values in (metrics or {}).values():
            if isinstance(values.get("questions"), list):
                return len(values["questions"])
    return None


def build_quality_summary(results_dir: Path) -> Dict[str, Any]:
    """Summaries of the saved retrieval-only and full-pipeline runs for each question set."""
    datasets = []
    for key, label, retrieval_file, full_file in DATASETS:
        retrieval = _load(results_dir / retrieval_file)
        full = _load(results_dir / full_file)
        datasets.append({
            "key": key,
            "label": label,
            "question_count": _question_count(retrieval, full),
            "retrieval": _retrieval_rows(retrieval),
            "full_pipeline": _full_row(full),
        })
    return {"datasets": datasets, "note": NOTE}
