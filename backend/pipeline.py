"""The single question-answering pipeline shared by /ask and the evaluation harness.

Stages: retrieval (with policy versions / as_of_date), policy-graph expansion, the relevance
gate, generation, then citations and the "Policy version(s) used" footer. Generation errors
propagate to the caller (the API maps them to HTTP errors, the evaluation records them).
"""

import time
from dataclasses import dataclass
from typing import Any, Callable, List, Optional, Tuple

from backend.generation.answer_generator import REFUSAL_RESPONSE
from backend.models.api import AskRequest, AskResponse, Citation, GraphLink, RetrievedChunk
from backend.models.search import SearchResult
from backend.retrieval.policy_graph import PolicyGraph, search_across_documents
from backend.retrieval.relevance_gate import RefusalDecision, decide_refusal


@dataclass
class PipelineOutcome:
    """Everything the pipeline produced for one question."""

    response: AskResponse
    results: List[SearchResult]
    decision: RefusalDecision
    generated: bool


def retrieve_and_gate(
    request: AskRequest,
    *,
    search_fn: Callable[..., List[SearchResult]],
    threshold: float,
    graph: Optional[PolicyGraph] = None,
) -> Tuple[List[SearchResult], List[dict], RefusalDecision]:
    """Retrieve (versions, as_of_date, graph expansion) and apply the relevance gate."""
    results, links = search_across_documents(
        search_fn=search_fn,
        query=request.query,
        mode=request.mode,
        filters=request.filters,
        top_k=request.top_k,
        as_of_date=request.as_of_date,
        graph=graph,
    )
    return results, links, decide_refusal(results, request.mode, threshold)


def _retrieved_chunks(results: List[SearchResult]) -> List[RetrievedChunk]:
    return [
        RetrievedChunk(
            chunk_id=r.chunk_id, content=r.content, document=r.source, page=r.page,
            section=r.section, score=r.score, rank=r.rank, doc_id=r.doc_id,
            version=r.version, effective_date=r.effective_date,
        )
        for r in results
    ]


def _format_date(value: Any) -> str:
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value) if value else "unknown"


def _version_footer(results: List[SearchResult]) -> str:
    used = {
        (r.source, r.version, r.effective_date)
        for r in results
        if r.version or r.effective_date
    }
    if not used:
        return ""
    details = "; ".join(
        f"{document}, version {version or 'unknown'}, effective {_format_date(effective)}"
        for document, version, effective in sorted(
            used, key=lambda item: (item[0], item[1] or "", _format_date(item[2]))
        )
    )
    return f"\n\nPolicy version(s) used: {details}."


def run_ask_pipeline(
    request: AskRequest,
    *,
    search_fn: Callable[..., List[SearchResult]],
    generator_factory: Callable[[], Any],
    threshold: float,
    graph: Optional[PolicyGraph] = None,
    generate: bool = True,
) -> PipelineOutcome:
    """Answer one question end to end; the one code path behind /ask and the evaluation.

    ``generator_factory`` is only called when the gate lets the question through. With
    ``generate=False`` the pipeline stops after the gate (retrieval-only evaluation).
    """
    start = time.perf_counter()
    results, links, decision = retrieve_and_gate(
        request, search_fn=search_fn, threshold=threshold, graph=graph
    )
    graph_links = [GraphLink(**link) for link in links]
    retrieved = _retrieved_chunks(results)

    def respond(answer: str, citations: List[Citation], refused: bool) -> AskResponse:
        return AskResponse(
            answer=answer, citations=citations, retrieved_chunks=retrieved, mode=request.mode,
            latency_ms=(time.perf_counter() - start) * 1000, refused=refused, links_used=graph_links,
        )

    if decision.refuse:
        return PipelineOutcome(respond(REFUSAL_RESPONSE, [], True), results, decision, False)
    if not generate:
        return PipelineOutcome(respond("", [], False), results, decision, False)

    answer = generator_factory().generate(request.query, results)
    refused = answer == REFUSAL_RESPONSE
    citations: List[Citation] = []
    seen = set()
    for result in results:
        key = (result.source, result.page, result.section)
        if key not in seen:
            citations.append(Citation(
                document=result.source, page=result.page, section=result.section,
                version=result.version, effective_date=result.effective_date,
            ))
            seen.add(key)
    if not refused:
        answer = answer.rstrip() + _version_footer(results)
    return PipelineOutcome(respond(answer, [] if refused else citations, refused), results, decision, True)
