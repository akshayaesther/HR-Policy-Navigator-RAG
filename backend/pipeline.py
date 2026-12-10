"""The single question-answering pipeline shared by /ask and the evaluation harness.

Stages: retrieval (with policy versions / as_of_date), policy-graph expansion, the relevance
gate, generation, then citations and the "Policy version(s) used" footer. Generation errors
propagate to the caller (the API maps them to HTTP errors, the evaluation records them).
"""

import time
from dataclasses import dataclass
from typing import Any, Callable, List, Optional, Set, Tuple

from backend.generation.answer_generator import REFUSAL_RESPONSE
from backend.generation.claims import has_factual_claim
from backend.generation.prompts import is_mixed_refusal, is_refusal
from backend.generation.citation_validator import CitationCheck, DocumentRegistry, validate_citations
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
    citation_check: Optional[CitationCheck] = None
    mixed_refusal: bool = False  # refusal sentence plus extra text (reported as an exact refusal)
    raw_reply: Optional[str] = None  # the model's unmodified reply, kept for the evaluation record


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


def _version_footer(results: List[SearchResult], cited: Optional[Set[str]] = None) -> str:
    """Versions of the documents the answer cited (and the citation validator accepted), nothing else.

    ``cited`` holds canonical lower-case file names; with no cited documents there is no footer.
    """
    used = {
        (r.source, r.version, r.effective_date)
        for r in results
        if (r.version or r.effective_date) and cited and r.source.lower() in cited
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
    registry: Optional[DocumentRegistry] = None,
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

    def respond(
        answer: str, citations: List[Citation], refused: bool, unverified: Optional[List[str]] = None,
        mixed_refusal: bool = False, cited_documents: Optional[List[str]] = None, unverified_answer: bool = False,
    ) -> AskResponse:
        return AskResponse(
            answer=answer, citations=citations, retrieved_chunks=retrieved, mode=request.mode,
            latency_ms=(time.perf_counter() - start) * 1000, refused=refused, links_used=graph_links,
            unverified_citations=unverified or [], mixed_refusal=mixed_refusal,
            cited_documents=cited_documents or [], unverified=unverified_answer,
        )

    if decision.refuse:
        return PipelineOutcome(respond(REFUSAL_RESPONSE, [], True), results, decision, False)
    if not generate:
        return PipelineOutcome(respond("", [], False), results, decision, False)

    answer = raw_reply = generator_factory().generate(request.query, results)
    # One refusal rule (prompts.is_refusal): any reply containing the refusal sentence is a refusal.
    refused = is_refusal(answer)
    mixed = is_mixed_refusal(answer)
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
    if mixed:
        # Refusal sentence plus explanation: report it as a refusal (exact sentence, refused=true) but keep
        # the retrieved sources readable, listing the documents the model itself cited first.
        cited = set(validate_citations(answer, results, registry).cited_documents)
        citations.sort(key=lambda c: c.document.lower() not in cited)
        return PipelineOutcome(respond(REFUSAL_RESPONSE, citations, True, None, True), results, decision, True, None, True, answer)
    check = None if refused else validate_citations(answer, results, registry)
    if refused:
        return PipelineOutcome(respond(REFUSAL_RESPONSE, [], True), results, decision, True)
    unverified_answer = not check.has_valid_citation and has_factual_claim(answer)
    answer = answer.rstrip() + _version_footer(results, set(check.cited_documents))
    response = respond(
        answer, citations, False, check.problems, False, check.cited_documents, unverified_answer
    )
    return PipelineOutcome(response, results, decision, True, check, False, raw_reply)
