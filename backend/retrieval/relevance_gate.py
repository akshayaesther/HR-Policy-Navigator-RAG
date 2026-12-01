"""Single refusal gate shared by the /ask endpoint and the evaluation harness.

The gate decides, before any LLM call, whether retrieval found evidence worth
answering from. It reads the cross-encoder score, which is a raw logit (roughly
-12 to +9 on the sample corpus), not a probability, so the threshold is a logit
value configured through ``RELEVANCE_SCORE_THRESHOLD``.
"""

from dataclasses import dataclass
from typing import Optional, Sequence

from backend.models.search import SearchResult

GRAPH_EXPANDED_FLAG = "graph_expanded"


@dataclass(frozen=True)
class RefusalDecision:
    """Outcome of the relevance gate with the evidence that produced it."""

    refuse: bool
    reason: str
    best_score: Optional[float]
    threshold: Optional[float]


def scored_evidence(results: Sequence[SearchResult]) -> list[SearchResult]:
    """Return only results that were scored by retrieval.

    Chunks added by policy-graph expansion carry a fixed placeholder score, not a
    relevance score, so they must never count as evidence for answering.
    """
    return [r for r in results if not r.metadata.get(GRAPH_EXPANDED_FLAG)]


def decide_refusal(
    results: Sequence[SearchResult],
    mode: str,
    threshold: float,
) -> RefusalDecision:
    """Decide whether to refuse because retrieval found no relevant evidence.

    Refuse when nothing was retrieved. In ``hybrid_rerank`` mode also refuse when
    the best cross-encoder logit is below ``threshold``. Other modes produce
    scores on different scales (RRF, BM25, cosine), so only emptiness is checked.
    """
    evidence = scored_evidence(results)
    if not evidence:
        return RefusalDecision(True, "no_results", None, threshold)
    if mode != "hybrid_rerank":
        return RefusalDecision(False, "not_reranked", None, None)
    best_score = max(r.score for r in evidence)
    if best_score < threshold:
        return RefusalDecision(True, "below_threshold", best_score, threshold)
    return RefusalDecision(False, "relevant", best_score, threshold)
