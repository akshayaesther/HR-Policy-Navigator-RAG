"""The retrieval quality gate used by CI: compare measured Hit@5 and MRR with the configured minimums."""

from typing import Dict, List

from backend.config import Settings

GATED_MODE = "hybrid+rerank"


def check_thresholds(retrieval: Dict[str, Dict], settings: Settings) -> List[str]:
    """Return one message per failed check (an empty list means the gate passes)."""
    if GATED_MODE not in retrieval:
        return [f"mode '{GATED_MODE}' is missing from the evaluation output"]
    measured = retrieval[GATED_MODE]
    failures: List[str] = []
    for key, minimum, label in (
        ("hit@5", settings.ci_min_hit_at_5, "Hit@5"),
        ("mrr", settings.ci_min_mrr, "MRR"),
    ):
        value = measured.get(key)
        if value is None or value < minimum:
            failures.append(f"{label} {value} is below the minimum {minimum} ({GATED_MODE})")
    return failures
