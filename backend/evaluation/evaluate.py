"""Deterministic evaluation for the HR policy retrieval and answer system."""

import argparse
import json
import re
import shutil
import tempfile
import time
from datetime import date
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

from backend.config import Settings
from backend.evaluation.answer_checker import check_answer, check_facts
from backend.evaluation.answer_rules import ANSWER_RULES
from backend.generation.citation_validator import DocumentRegistry
from backend.models.api import AskRequest
from backend.pipeline import run_ask_pipeline
from backend.embeddings.vector_store import ChromaVectorStore
from backend.generation.answer_generator import (
    AnswerGenerator,
    OllamaResponseError,
    OllamaTimeoutError,
    OllamaUnavailableError,
    REFUSAL_RESPONSE,
)
from backend.ingestion.document_loader import DocumentLoader
from backend.models.search import SearchResult
from backend.retrieval.bm25_index import BM25Index
from backend.retrieval.hybrid_search import HybridSearchEngine
from backend.retrieval.policy_graph import PolicyGraph
from backend.retrieval.reranker import CrossEncoderReranker


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
DATASET_PATH = REPOSITORY_ROOT / "backend" / "evaluation" / "questions.json"
HELDOUT_PATH = REPOSITORY_ROOT / "backend" / "evaluation" / "heldout_questions.json"
DOCUMENTS_DIR = REPOSITORY_ROOT / "backend" / "data" / "documents"
RESULTS_DIR = REPOSITORY_ROOT / "results"
REPORT_PATH = REPOSITORY_ROOT / "docs" / "evaluation_results.md"


def load_dataset(path: Path = DATASET_PATH, strict: bool = True) -> List[Dict]:
    with path.open("r", encoding="utf-8") as dataset_file:
        data = json.load(dataset_file)
    if not isinstance(data, list):
        raise ValueError("Evaluation dataset must be a JSON list.")
    required = {"question", "expected_source", "expected_page", "reference_answer", "type"}
    for index, item in enumerate(data):
        missing = required - set(item)
        if missing:
            raise ValueError(f"Question {index + 1} is missing: {sorted(missing)}")
    if not strict:
        return data
    if len(data) != 30:
        raise ValueError(f"Evaluation dataset must contain 30 questions, found {len(data)}.")
    if sum(item["type"] == "out-of-scope" for item in data) < 5:
        raise ValueError("Evaluation dataset needs at least five out-of-scope questions.")
    if sum(item["type"] == "cross-document" for item in data) < 3:
        raise ValueError("Evaluation dataset needs at least three cross-document questions.")
    if sum(item["type"] == "version" or "as_of_date" in item for item in data) < 3:
        raise ValueError("Evaluation dataset needs at least three version questions.")
    return data


def _status_chunks(chunks):
    """Mark the latest effective leave-policy version active and older chunks superseded."""
    families = {}
    for chunk in chunks:
        families.setdefault(chunk.doc_id or chunk.source, []).append(chunk)
    for family_chunks in families.values():
        versions = {
            (chunk.version or "", chunk.effective_date or "")
            for chunk in family_chunks
        }
        latest = max(
            versions,
            key=lambda item: (
                tuple(int(part) for part in item[0].split(".") if part.isdigit()) if item[0] else (),
                item[1],
            ),
        )
        for chunk in family_chunks:
            chunk.status = (
                "active"
                if (chunk.version or "", chunk.effective_date or "") == latest
                else "superseded"
            )


def build_temp_retriever(temp_dir: Path) -> Tuple[HybridSearchEngine, PolicyGraph]:
    settings = Settings(
        base_dir=temp_dir,
        documents_dir=temp_dir / "documents",
        vectorstore_dir=temp_dir / "vectorstore",
    )
    vector_store = ChromaVectorStore(
        persist_dir=temp_dir / "vectorstore",
        collection_name="evaluation_collection",
    )
    bm25 = BM25Index(index_path=temp_dir / "vectorstore" / "bm25.pkl")

    all_chunks = []
    loader = DocumentLoader()
    for document_path in sorted(DOCUMENTS_DIR.glob("*.pdf")):
        chunks, _ = loader.load_and_chunk(document_path)
        all_chunks.extend(chunks)

    _status_chunks(all_chunks)
    vector_store.add_chunks(all_chunks)
    bm25.index_chunks(all_chunks)

    reranker = CrossEncoderReranker()
    engine = HybridSearchEngine(
        vector_store=vector_store,
        bm25_index=bm25,
        reranker=reranker,
    )
    graph = PolicyGraph(temp_dir / "vectorstore" / "policy_graph.json")
    graph.rebuild(all_chunks)
    return engine, graph


def exact_citation_match(result: SearchResult, item: Dict) -> bool:
    sources = item.get("expected_sources") or [item["expected_source"]]
    pages = item.get("expected_pages") or [item["expected_page"]]
    pairs = set(zip(sources, pages))
    return (result.source, result.page) in pairs


def citation_pass(results: List[SearchResult], item: Dict) -> bool:
    if item["type"] == "out-of-scope":
        return True
    if item.get("expected_sources"):
        expected_pages = item.get("expected_pages") or [item["expected_page"]]
        expected_pairs = set(zip(item["expected_sources"], expected_pages))
        found_pairs = {(result.source, result.page) for result in results[:5]}
        return expected_pairs.issubset(found_pairs)
    expected_source = item["expected_source"]
    expected_page = item["expected_page"]
    return any(
        result.source == expected_source and result.page == expected_page
        for result in results[:5]
    )


def hit_pass(results: List[SearchResult], item: Dict) -> Tuple[bool, int]:
    """Return whether a top-5 hit passed and its first matching rank."""
    if item["type"] == "out-of-scope":
        return False, 0
    if item.get("expected_sources"):
        primary_pair = (item["expected_source"], item["expected_page"])
        for rank, result in enumerate(results[:5], start=1):
            if (result.source, result.page) == primary_pair:
                return True, rank
        return False, 0
    for rank, result in enumerate(results[:5], start=1):
        if result.source == item["expected_source"] and result.page == item["expected_page"]:
            return True, rank
    return False, 0


def _mode_name(mode: str) -> str:
    return {
        "dense": "dense-only",
        "bm25": "BM25-only",
        "hybrid": "hybrid",
        "hybrid_rerank": "hybrid+rerank",
    }[mode]


def evaluate_retrieval(
    dataset: List[Dict],
    engine: HybridSearchEngine,
    graph: PolicyGraph,
) -> Dict:
    mode_names = ("dense", "bm25", "hybrid", "hybrid_rerank")
    output: Dict[str, Dict] = {}

    for mode in mode_names:
        hit_count = 0
        reciprocal_ranks: List[float] = []
        citation_correct = 0
        refusal_correct = 0
        latencies: List[float] = []
        question_details: List[Dict] = []
        threshold = engine.settings.relevance_score_threshold
        in_scope_count = sum(item["type"] != "out-of-scope" for item in dataset)

        for item in dataset:
            as_of_date = date.fromisoformat(item["as_of_date"]) if item.get("as_of_date") else None
            started = time.perf_counter()
            if mode == "hybrid_rerank":
                # Same pipeline as /ask (versions, as_of_date, graph expansion, gate), stopped
                # before generation so this table stays retrieval-only.
                outcome = run_ask_pipeline(
                    AskRequest(query=item["question"], mode=mode, as_of_date=as_of_date),
                    search_fn=engine.search,
                    generator_factory=lambda: None,
                    threshold=threshold,
                    graph=graph,
                    generate=False,
                )
                results = outcome.results
                best_score = outcome.decision.best_score if outcome.decision.best_score is not None else 0.0
                threshold_refused = outcome.decision.refuse
            else:
                results = engine.search(
                    query=item["question"],
                    mode=mode,
                    top_k=10,
                    as_of_date=as_of_date,
                )
                best_score = max((result.score for result in results), default=0.0)
                threshold_refused = False
            latencies.append((time.perf_counter() - started) * 1000)

            if item["type"] != "out-of-scope":
                correct_hit, first_rank = hit_pass(results, item)
            else:
                correct_hit = False
                first_rank = 0

            citation_ok = False
            if item["type"] != "out-of-scope":
                if correct_hit:
                    hit_count += 1
                    reciprocal_ranks.append(1.0 / first_rank)
                else:
                    reciprocal_ranks.append(0.0)
                citation_ok = citation_pass(results, item)
                citation_correct += int(citation_ok)

            refusal_ok: Optional[bool] = None
            if mode == "hybrid_rerank":
                refusal_ok = threshold_refused if item["type"] == "out-of-scope" else not threshold_refused
                refusal_correct += int(refusal_ok)

            question_details.append({
                "question": item["question"],
                "type": item["type"],
                "expected_source": item["expected_source"],
                "expected_page": item["expected_page"],
                "expected_sources": item.get("expected_sources"),
                "expected_pages": item.get("expected_pages"),
                "hit@5": bool(correct_hit) if item["type"] != "out-of-scope" else None,
                "mrr_rank": first_rank,
                "citation_correct": bool(citation_ok) if item["type"] != "out-of-scope" else None,
                "best_reranker_score": round(best_score, 4) if mode == "hybrid_rerank" else None,
                "threshold": threshold if mode == "hybrid_rerank" else None,
                "refused": threshold_refused if mode == "hybrid_rerank" else None,
                "refusal_correct": refusal_ok,
                "returned": [
                    {
                        "source": result.source,
                        "page": result.page,
                        "score": result.score,
                    }
                    for result in results[:5]
                ],
            })

        output[_mode_name(mode)] = {
            "hit@5": round(hit_count / in_scope_count, 4),
            "mrr": round(sum(reciprocal_ranks) / in_scope_count, 4),
            "citation_accuracy": round(citation_correct / in_scope_count, 4),
            "refusal_accuracy": (
                round(refusal_correct / len(dataset), 4)
                if mode == "hybrid_rerank"
                else None
            ),
            "average_latency_ms": round(sum(latencies) / len(latencies), 2),
            "questions": question_details,
        }
    return output


KEY_FACTS: Dict[str, List[str]] = {
    # Each entry is one required fact; "a|b" means either wording is accepted.
    "How many annual leave days do full-time employees receive?": ["24"],
    "What is the monthly annual leave accrual in the revised policy?": ["2.0|2 paid|2 working|2 days"],
    "How many leave days may be carried over under the revised policy?": ["8|eight"],
    "How many health and wellness days are provided?": ["12|twelve"],
    "How much primary parental leave is available in policy v2?": ["16|sixteen"],
    "How many annual leave days were allowed on June 1, 2024?": ["20|twenty"],
    "What was the carryover limit under the first leave policy?": ["5|five"],
    "What parental leave entitlement applied before the 2025 revision?": ["12|twelve", "4|four"],
    "What are the three hybrid work classifications?": ["office-first", "hybrid", "remote"],
    "What core hours must remote staff remain accessible?": ["10", "4"],
    "How much is the monthly internet subsidy?": ["60"],
    "Do work-from-home days reduce annual leave balance?": ["unauthorized|unapproved", "leave"],
    "How does the leave policy interact with unauthorized remote work?": ["override|deduct|deducted", "leave"],
    "Which policy governs pre-approved leave during scheduled remote days?": ["leave", "hris"],
    "What is the gift threshold in the code of conduct?": ["50"],
    "What reporting choices exist for whistleblower concerns?": ["hotline", "people operations"],
    "Is secondary employment allowed with a competitor?": [
        "forbidden|not allowed|prohibited", "authorization|approval",
    ],
    "When do employees become eligible for benefits?": ["first day", "month"],
    "What is the Core HDHP family out-of-pocket maximum?": ["12000"],
    "How much HSA money does the employer contribute for family coverage?": ["1500"],
    "How many free EAP sessions are available per issue?": ["8|eight"],
    "What is the maximum domestic flight reimbursement class?": ["economy"],
    "What happens to unlabeled items in the break-room refrigerator?": ["dispose|disposed|discard|thrown"],
    "How long must employees wait before found items are donated?": ["45|forty-five"],
    "What notice is visible in the scanned employee notice?": ["emergency", "closure"],
    # Held-out questions
    "How many days of bereavement leave for an immediate family member were allowed under the original leave policy?": ["5|five"],
    "If an employee works remotely abroad without approval, what happens to their annual leave balance?": ["deduct|deducted|deduction"],
    "How much is the annual wellness reimbursement?": ["500"],
    "Who must pre-clear a gift to a government official?": ["general counsel"],
    "What is the per diem meal limit for domestic travel?": ["65|sixty-five"],
}


# Expected facts that were replaced after a correction (see docs/evaluation_question_changelog.md), so the
# report can show the score both before and after the change.
SUPERSEDED_KEY_FACTS: Dict[str, List[str]] = {
    "What happens to unlabeled items in the break-room refrigerator?": ["friday", "dispose|disposed|discard|thrown"],
}


def rescored_with(questions: List[Dict], overrides: Dict[str, List[str]]) -> int:
    """In-scope questions answered correctly if ``overrides`` replaced the current expected facts (saved answers only).

    Uses the presence-only checker the saved runs were scored with, so the published table stays reproducible.
    """
    correct = 0
    for q in questions:
        if q["type"] == "out-of-scope" or q["refused"] or q.get("errored"):
            continue
        facts = overrides.get(q["question"], KEY_FACTS.get(q["question"], []))
        correct += int(check_facts(q["answer"], facts))
    return correct


def run_full_evaluation(
    dataset: List[Dict],
    engine: HybridSearchEngine,
    graph: PolicyGraph,
    generator: Optional[AnswerGenerator] = None,
) -> Dict:
    """Run every question through the same pipeline as /ask, including generation."""
    generator = generator or AnswerGenerator()
    registry = DocumentRegistry.from_directory(DOCUMENTS_DIR)
    threshold = engine.settings.relevance_score_threshold
    details = []
    latencies = []
    refusal_correct = 0
    citation_correct = 0
    hit_count = 0
    reciprocal_ranks = []
    in_scope_count = 0
    error_count = 0

    for item in dataset:
        started = time.perf_counter()
        as_of_date = date.fromisoformat(item["as_of_date"]) if item.get("as_of_date") else None
        errored = False
        try:
            outcome = run_ask_pipeline(
                AskRequest(query=item["question"], as_of_date=as_of_date),
                search_fn=engine.search,
                generator_factory=lambda: generator,
                threshold=threshold,
                graph=graph,
                registry=registry,
            )
            results = outcome.results
            answer = outcome.response.answer
            refused = outcome.response.refused
            gate_refused = outcome.decision.refuse
            mixed = outcome.mixed_refusal
            raw_reply = outcome.raw_reply
            best_score = outcome.decision.best_score if outcome.decision.best_score is not None else 0.0
            prompt_text = (
                generator.build_prompt(
                    item["question"], results,
                    group_by_document=getattr(getattr(generator, "settings", None), "group_context_by_document", False),
                ) if outcome.generated else None
            )
            unverified = outcome.response.unverified_citations
        except (OllamaTimeoutError, OllamaUnavailableError, OllamaResponseError) as exc:
            # Retrieval ran before generation failed; redo it (no model call) to keep the evidence.
            outcome = run_ask_pipeline(
                AskRequest(query=item["question"], as_of_date=as_of_date),
                search_fn=engine.search, generator_factory=lambda: None,
                threshold=threshold, graph=graph, generate=False,
            )
            results = outcome.results
            answer = f"ERROR: {exc}"
            refused = False
            gate_refused = False
            best_score = outcome.decision.best_score or 0.0
            prompt_text = None
            unverified = []
            mixed = False
            raw_reply = None
            errored = True
        latencies.append((time.perf_counter() - started) * 1000)

        out_of_scope = item["type"] == "out-of-scope"
        if not out_of_scope:
            in_scope_count += 1
        refusal_ok = refused if out_of_scope else not refused
        if errored:
            refusal_ok = False  # a failed generation call is never a correct decision
        error_count += int(errored)
        refusal_correct += int(refusal_ok)

        hit, rank = (False, 0)
        citation_ok = True
        if not out_of_scope:
            hit, rank = hit_pass(results, item)
            hit_count += int(hit)
            reciprocal_ranks.append(1.0 / rank if rank else 0.0)
            citation_ok = citation_pass(results, item)
            citation_correct += int(citation_ok)

        if out_of_scope:
            answer_correct: Optional[bool] = refused and not errored
        elif refused or errored:
            answer_correct = False
        else:
            answer_correct = check_answer(
                answer, KEY_FACTS.get(item["question"], []), ANSWER_RULES.get(item["question"])
            )
        details.append({
            "question": item["question"],
            "type": item["type"],
            "reference_answer": item.get("reference_answer"),
            "answer": answer,
            "refused": refused,
            "refused_by": ("gate" if gate_refused else "model" if refused else None),
            "mixed_refusal": mixed,
            "raw_model_reply": raw_reply if mixed else None,
            "errored": errored,
            "best_reranker_score": round(best_score, 4),
            "threshold": threshold,
            "answer_correct": answer_correct,
            "hit@5": hit if not out_of_scope else None,
            "mrr_rank": rank,
            "citation_correct": citation_ok,
            "unverified_citations": unverified,
            "latency_ms": round(latencies[-1], 1),
            "prompt_tokens_estimate": len(prompt_text) // 4 if prompt_text else None,
            "returned": [
                {
                    "source": r.source, "page": r.page, "score": r.score,
                    "version": r.version, "graph_expanded": bool(r.metadata.get("graph_expanded")),
                }
                for r in results
            ],
        })

    return {
        "hybrid+rerank_full": {
            "hit@5": round(hit_count / in_scope_count, 4),
            "mrr": round(sum(reciprocal_ranks) / in_scope_count, 4),
            "citation_accuracy": round(citation_correct / in_scope_count, 4),
            "refusal_accuracy": round(refusal_correct / len(dataset), 4),
            "generation_errors": error_count,
            "answer_correctness": round(
                sum(1 for d in details if d["type"] != "out-of-scope" and d["answer_correct"] is True)
                / in_scope_count,
                4,
            ),
            "average_latency_ms": round(sum(latencies) / len(latencies), 2),
            "questions": details,
        }
    }


def run_ragas(dataset: List[Dict], engine: HybridSearchEngine) -> Dict:
    """Optional Ragas runner; no Ragas calls occur unless --ragas is supplied."""
    try:
        from ragas import evaluate
        from datasets import Dataset
    except ImportError as exc:
        raise RuntimeError("Ragas evaluation requires the optional 'ragas' and 'datasets' packages.") from exc

    generator = AnswerGenerator()
    records = []
    for item in dataset:
        as_of_date = date.fromisoformat(item["as_of_date"]) if item.get("as_of_date") else None
        results = engine.search("hybrid_rerank", item["question"], top_k=5, as_of_date=as_of_date) if False else engine.search(
            query=item["question"], mode="hybrid_rerank", top_k=5, as_of_date=as_of_date
        )
        contexts = [f"{result.source} page {result.page}: {result.content}" for result in results]
        answer = REFUSAL_RESPONSE if item["type"] == "out-of-scope" else generator.generate(item["question"], results)
        records.append({
            "question": item["question"],
            "answer": answer,
            "contexts": contexts,
            "reference": item["reference_answer"],
        })
    result = evaluate(Dataset.from_list(records))
    return {key: float(value) for key, value in result.items()}


def markdown_report(retrieval: Dict, full: Optional[Dict] = None, dataset: Optional[List[Dict]] = None) -> str:
    lines = [
        "# Evaluation Results",
        "",
        "Results were produced by `backend/evaluation/evaluate.py` using the real sample PDFs "
        "in a temporary Chroma/BM25 index.",
        "",
        "How the refusal threshold was chosen and validated: see `docs/refusal_threshold.md`.",
        "",
        "## Metric formulas",
        "",
        "- **Hit@5:** number of in-scope questions where the primary expected document and page "
        "appear in the top 5 / 25 in-scope questions. Out-of-scope questions are excluded.",
        "- **MRR:** sum of `1 / rank_of_first_primary_expected_document_page` for in-scope "
        "questions / 25 in-scope questions. Misses contribute zero.",
        "- **Citation accuracy:** number of in-scope questions where every expected document/page "
        "pair appears in the top 5 / 25 in-scope questions.",
        "- **Hit@5, MRR and citation accuracy are in-scope only.** Citation accuracy can therefore "
        "not exceed Hit@5 for the single-document definition used here: a single-document question "
        "uses the same document/page pair. For cross-document questions, Hit@5 uses the primary "
        "pair while citation accuracy additionally requires every listed document/page pair.",
        "- **Refusal accuracy:** hybrid+rerank only. "
        "Number of all 30 questions whose refusal decision matches its type / 30. "
        "For out-of-scope questions, the system must refuse; for in-scope questions, it must not refuse.",
        "The decision comes from `backend.retrieval.relevance_gate.decide_refusal`, the same function `/ask` "
        "uses (configurable `RELEVANCE_SCORE_THRESHOLD`, a raw cross-encoder logit: refuse when the best "
        "reranker score is below it).",
        "- **Average latency:** sum of per-question retrieval or full-call latency / number of calls.",
        "",
        "## Retrieval-only metrics",
        "",
        "| Mode | Hit@5 | MRR | Citation accuracy | Refusal accuracy | Avg latency (ms) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for mode, metrics in retrieval.items():
        refusal = "N/A" if metrics["refusal_accuracy"] is None else f"{metrics['refusal_accuracy']:.4f}"
        lines.append(
            f"| {mode} | {metrics['hit@5']:.4f} | {metrics['mrr']:.4f} | "
            f"{metrics['citation_accuracy']:.4f} | {refusal} | "
            f"{metrics['average_latency_ms']:.2f} |"
        )

    rerank_details = retrieval["hybrid+rerank"]["questions"]
    lines.extend(["", "## hybrid+rerank threshold evidence", "", "| Question | Type | Best reranker score | Threshold | Refused | Refusal correct? |", "|---|---|---:|---:|---|---|"])
    for detail in rerank_details:
        refused = "yes" if detail["refused"] else "no"
        correct = "yes" if detail["refusal_correct"] else "no"
        lines.append(
            f"| {detail['question']} | {detail['type']} | "
            f"{detail['best_reranker_score']:.4f} | {detail['threshold']:.4f} | "
            f"{refused} | {correct} |"
        )

    lines.extend(["", "## Per-question retrieval results", "", "| Question | Type | Expected source/page | Dense hit/rank | BM25 hit/rank | Hybrid hit/rank | Hybrid+rerank hit/rank |", "|---|---|---|---|---|---|---|"])
    for index, item in enumerate(dataset or [], start=0):
        if item["type"] == "out-of-scope":
            expected = "out-of-scope"
        else:
            expected = f"{item['expected_source']} p{item['expected_page']}"
        mode_cells = []
        for mode in ("dense-only", "BM25-only", "hybrid", "hybrid+rerank"):
            detail = retrieval[mode]["questions"][index]
            if item["type"] == "out-of-scope":
                mode_cells.append("N/A")
            else:
                mode_cells.append(
                    f"{'yes' if detail['hit@5'] else 'no'} / "
                    f"{detail['mrr_rank'] if detail['mrr_rank'] else '-'}"
                )
        lines.append(
            f"| {item['question']} | {item['type']} | {expected} | "
            f"{mode_cells[0]} | {mode_cells[1]} | {mode_cells[2]} | {mode_cells[3]} |"
        )

    lines.extend(["", "## Retrieval-only failures", ""])
    for mode, metrics in retrieval.items():
        failures = [
            detail for detail in metrics["questions"]
            if detail["type"] != "out-of-scope" and not detail["hit@5"]
        ]
        lines.append(f"### {mode}")
        if not failures:
            lines.append("No in-scope retrieval misses.")
        else:
            for detail in failures:
                top = ", ".join(
                    f"{item['source']} p{item['page']}"
                    for item in detail["returned"]
                ) or "no results"
                lines.append(f"- **{detail['question']}** — top results: {top}")

    if full:
        lines.extend([
            "", "## Full Ollama evaluation", "",
            "An earlier full run (before the Ollama timeout was raised from 60 s to 300 s) was **invalid**: "
            "most answers hit the 60 s timeout and were mis-reported as \"Ollama unavailable\". "
            "Its answer-correctness, refusal and latency figures have been removed. "
            "This run uses `OLLAMA_REQUEST_TIMEOUT=300`; any generation error is now counted as a failure, "
            "never as a correct refusal decision.",
            "",
        ])
        for mode, metrics in full.items():
            lines.append(
                f"| Metric | Result |\n|---|---:|\n"
                f"| Hit@5 (25 in-scope) | {metrics['hit@5']:.4f} |\n"
                f"| MRR (25 in-scope) | {metrics['mrr']:.4f} |\n"
                f"| Citation accuracy (25 in-scope) | {metrics['citation_accuracy']:.4f} |\n"
                f"| Refusal accuracy (30 questions) | {metrics['refusal_accuracy']:.4f} |\n"
                f"| Answer correctness (25 in-scope) | {metrics['answer_correctness']:.4f} |\n"
                f"| Generation errors (timeouts etc., counted as failures) | {metrics.get('generation_errors', 0)} |\n"
                f"| Average latency (ms) | {metrics['average_latency_ms']:.2f} |\n"
                f"\n### Full hybrid+rerank per-question answers\n\n"
                f"| Question | Type | Answer correct? | Refused? | Best reranker score | Failure/reason |\n"
                f"|---|---|---|---|---:|---|\n"
            )
            for detail in metrics["questions"]:
                if detail["type"] == "out-of-scope":
                    if detail["refused"]:
                        failure = "-"
                    else:
                        failure = "Out-of-scope question was not refused"
                elif detail["answer_correct"] is False:
                    answer = detail.get("answer") or ""
                    if detail.get("errored"):
                        failure = answer.replace("ERROR: ", "Generation failed: ", 1)
                    elif detail["refused"] and detail["best_reranker_score"] < detail["threshold"]:
                        failure = "Refused by the retrieval gate (best reranker score below the threshold)"
                    elif detail["refused"]:
                        failure = "Refused by the model itself although retrieval passed the gate"
                    elif REFUSAL_RESPONSE in answer:
                        failure = "Answer text also contains the refusal sentence"
                    else:
                        failure = "Mechanical key-fact check failed (answer needs manual review)"
                elif detail["answer_correct"] is True:
                    failure = "-"
                else:
                    failure = "Answer correctness not determined"
                lines.append(
                    f"| {detail['question']} | {detail['type']} | "
                    f"{'yes' if detail['answer_correct'] is True else 'no' if detail['answer_correct'] is False else 'N/A'} | "
                    f"{'yes' if detail['refused'] else 'no'} | "
                    f"{detail['best_reranker_score']:.4f} | {failure} |"
                )
            lines.extend(answers_vs_references(metrics["questions"]))
            lines.append(
                f"\n**{mode}:** hit@5={metrics['hit@5']:.4f}, mrr={metrics['mrr']:.4f}, "
                f"citation_accuracy={metrics['citation_accuracy']:.4f}, "
                f"refusal_accuracy={metrics['refusal_accuracy']:.4f}, "
                f"average_latency_ms={metrics['average_latency_ms']:.2f}"
            )
    return "\n".join(lines) + "\n"


def answers_vs_references(questions: List[Dict]) -> List[str]:
    """Markdown table of every in-scope answer next to its reference answer, for review by eye."""

    def cell(text: Optional[str], limit: int = 260) -> str:
        flat = " ".join((text or "").split()).replace("|", "/")
        return flat if len(flat) <= limit else flat[:limit].rstrip() + "..."

    lines = [
        "",
        "### In-scope answers next to reference answers",
        "",
        "| # | Question | Reference answer | Model answer | Checker |",
        "|---:|---|---|---|---|",
    ]
    in_scope = [q for q in questions if q["type"] != "out-of-scope"]
    for number, detail in enumerate(in_scope, start=1):
        verdict = {True: "pass", False: "fail", None: "n/a"}[detail["answer_correct"]]
        lines.append(
            f"| {number} | {cell(detail['question'], 120)} | {cell(detail.get('reference_answer'), 160)} | "
            f"{cell(detail.get('answer'))} | {verdict} |"
        )
    return lines


def heldout_report(
    dataset: List[Dict],
    retrieval: Dict,
    full: Optional[Dict] = None,
) -> str:
    """Render the held-out section; these questions were not used to choose the threshold."""
    rerank = retrieval["hybrid+rerank"]
    lines = [
        "",
        "## Held-out validation (10 questions, not used to tune the threshold)",
        "",
        "Source: `backend/evaluation/heldout_questions.json`. The threshold was chosen on the original "
        "30 questions only; these results are reported separately.",
        "",
        "| Metric | Result |",
        "|---|---:|",
        f"| Hit@5 ({sum(i['type'] != 'out-of-scope' for i in dataset)} in-scope) | {rerank['hit@5']:.4f} |",
        f"| MRR | {rerank['mrr']:.4f} |",
        f"| Citation accuracy | {rerank['citation_accuracy']:.4f} |",
        f"| Refusal accuracy ({len(dataset)} questions, retrieval gate) | {rerank['refusal_accuracy']:.4f} |",
    ]
    if full:
        metrics = full["hybrid+rerank_full"]
        lines.append(f"| Refusal accuracy ({len(dataset)} questions, full Ollama) | {metrics['refusal_accuracy']:.4f} |")
        lines.append(f"| Answer correctness (in-scope) | {metrics['answer_correctness']:.4f} |")
    lines.extend([
        "",
        "| Question | Type | Best reranker score | Gate refused | Gate correct? |",
        "|---|---|---:|---|---|",
    ])
    for detail in sorted(rerank["questions"], key=lambda d: -d["best_reranker_score"]):
        lines.append(
            f"| {detail['question']} | {detail['type']} | {detail['best_reranker_score']:.4f} | "
            f"{'yes' if detail['refused'] else 'no'} | {'yes' if detail['refusal_correct'] else 'no'} |"
        )
    return "\n".join(lines) + "\n"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate HR policy retrieval.")
    parser.add_argument("--full", action="store_true", help="Call local Ollama for hybrid+rerank answers.")
    parser.add_argument("--ragas", action="store_true", help="Run optional Ragas evaluation against local Ollama.")
    parser.add_argument("--dataset", type=Path, default=DATASET_PATH)
    parser.add_argument(
        "--render-only",
        action="store_true",
        help="Rebuild docs/evaluation_results.md from the saved results/*.json without running anything.",
    )
    parser.add_argument(
        "--heldout",
        action="store_true",
        help="Also evaluate heldout_questions.json (never used to tune the threshold).",
    )
    return parser.parse_args()


def _latency_line(label: str, rows: List[Dict]) -> str:
    seconds = sorted(q["latency_ms"] / 1000 for q in rows)
    if not seconds:
        return f"| {label} | 0 | - | - |"
    median = seconds[len(seconds) // 2] if len(seconds) % 2 else (seconds[len(seconds) // 2 - 1] + seconds[len(seconds) // 2]) / 2
    return f"| {label} | {len(seconds)} | {median:.1f} | {seconds[-1]:.1f} |"


def latency_table(questions: List[Dict]) -> List[str]:
    """Measured per-question latency (retrieval + gate + generation), from the saved JSON only."""
    refused = [q for q in questions if q["refused"]]
    return [
        "| Group | Questions | Median s | Slowest s |", "|---|---:|---:|---:|",
        _latency_line("Answered", [q for q in questions if not q["refused"]]),
        _latency_line("Refused (all)", refused),
        _latency_line("  refused by the retrieval gate (no model call)", [q for q in refused if q.get("refused_by") == "gate"]),
        _latency_line("  refused by the model (full generation)", [q for q in refused if q.get("refused_by") == "model"]),
    ]


def extra_sections(full: Optional[Dict], heldout_full: Optional[Dict]) -> str:
    """Tuning-bias breakdown, latency statistics and the before/after table, all from saved JSON."""
    if not full:
        return ""
    questions = full["hybrid+rerank_full"]["questions"]
    diagnosis_path = RESULTS_DIR / "refusal_diagnosis.json"
    diagnosed = {r["question"] for r in json.loads(diagnosis_path.read_text(encoding="utf-8"))} if diagnosis_path.exists() else set()
    original = {q["question"] for q in questions}
    tuned_in = [q for q in questions if q["type"] != "out-of-scope" and q["question"] in diagnosed]
    other_in = [q for q in questions if q["type"] != "out-of-scope" and q["question"] not in diagnosed]
    oos = [q for q in questions if q["type"] == "out-of-scope"]
    ok = lambda rows, key="answer_correct": f"{sum(q[key] is True for q in rows)}/{len(rows)}"
    lines = [
        "", "## Which original questions were used for tuning (the 0.84 is NOT an unbiased figure)", "",
        "The refusal threshold was chosen on all 30 original questions, and the prompt (v6) was chosen on the 9 in-scope originals the model "
        "had refused plus the 5 out-of-scope originals (`results/refusal_diagnosis.json`, `results/prompt_experiment.json`). "
        "The in-scope answer-correctness figure therefore mixes tuned and untouched questions. Split:", "",
        "| Subset | Used for tuning? | Result |", "|---|---|---:|",
        f"| 9 in-scope originals the model had refused | yes (prompt tuning set) | {ok(tuned_in)} answered correctly |",
        f"| other {len(other_in)} in-scope originals | not used for prompt selection (threshold used all 30) | {ok(other_in)} answered correctly |",
        f"| 5 out-of-scope originals | yes (prompt tuning set) | {sum(q['refused'] for q in oos)}/{len(oos)} refused |", "",
        "Questions in the first row: " + "; ".join(f"*{q['question']}* ({'pass' if q['answer_correct'] else 'fail'})" for q in tuned_in) + ".", "",
        "The held-out 10 were not used to choose the threshold or the prompt, with one caveat: one held-out in-scope question appears in the "
        "refusal diagnosis (it was refused by the old prompt), and the held-out set was also used to validate v6. "
        "It is also easy (gap about 10.8 vs 2.96 logits), so treat 10/10 as weak evidence.", "",
        "## Measured latency (full evaluation JSON, non-streaming, 7B on CPU)", "",
        "Original 30:", "", *latency_table(questions), "",
    ]
    if heldout_full:
        lines += ["Held-out 10:", "", *latency_table(heldout_full["hybrid+rerank_full"]["questions"]), ""]
    mixed = sum(q.get("mixed_refusal", False) for q in questions)
    lines += [f"Refusal-rule note: {mixed} of the 30 originals were replies containing the refusal sentence plus extra text; the single rule "
              "(`prompts.is_refusal`) reports them as refused (`raw_model_reply` keeps the text).", ""]
    in_scope = sum(q["type"] != "out-of-scope" for q in questions)
    before_fix = rescored_with(questions, SUPERSEDED_KEY_FACTS)
    after_fix = rescored_with(questions, {})
    lines += [
        "## Refrigerator expected-facts correction: score before and after", "",
        "The question \"What happens to unlabeled items in the break-room refrigerator?\" required both \"Friday\" and \"dispose\"; "
        "it only asks what happens, so the expected facts were reduced to \"dispose\" (logged in `docs/evaluation_question_changelog.md`). "
        "Same saved answers, only that one entry differs; no other question or the checker changed.", "",
        "| Original 30 | In-scope answer correctness |", "|---|---:|",
        f"| Before the correction (facts: friday + dispose) | {before_fix}/{in_scope} = {before_fix / in_scope:.2f} |",
        f"| After the correction (fact: dispose) | {after_fix}/{in_scope} = {after_fix / in_scope:.2f} |", "",
    ]
    prev_full, prev_held = RESULTS_DIR / "previous_run" / "full.json", RESULTS_DIR / "previous_run" / "heldout_full.json"
    if prev_full.exists() and prev_held.exists():
        old = json.loads(prev_full.read_text(encoding="utf-8"))["metrics"]["hybrid+rerank_full"]
        old_h = json.loads(prev_held.read_text(encoding="utf-8"))["metrics"]["hybrid+rerank_full"]
        new = full["hybrid+rerank_full"]
        new_h = heldout_full["hybrid+rerank_full"] if heldout_full else None
        row = lambda name, key, fmt="{:.4f}": [name, fmt.format(old[key]), fmt.format(new[key]),
                                              fmt.format(old_h[key]), fmt.format(new_h[key]) if new_h else "-", ]
        table = [row("Refusal accuracy", "refusal_accuracy"), row("Answer correctness (in-scope)", "answer_correctness"),
                 row("Avg latency (ms)", "average_latency_ms", "{:.0f}")]
        lines += [
            "## Before / after", "",
            "**Before** = `results/previous_run/` (copies of `results/full.json` and `heldout_full.json` as committed in 481bacb, run on 2026-11-30 after the timeout was raised from 60 s to 300 s): "
            "plain retrieval path, original prompt, original answer checker. The JSON does not store the timeout; it is inferred from the report text and from "
            "an average latency of 74 s per question (impossible with a 60 s limit). No answer contains error or 'Ollama unavailable' text. The earlier 60 s run that did is not used anywhere. "
            "**After** = this run: shared pipeline, v6 prompt, rewritten checker, single refusal rule, citation validation. "
            "Refusal accuracy compares like with like; answer correctness does **not**, because the checker changed (the old one was stricter on "
            "some formats and looser on others) and the after-run's prompt was tuned on part of the set.", "",
            "| Metric | Before (30) | After (30) | Before held-out (10) | After held-out (10) |", "|---|---:|---:|---:|---:|",
            *["| " + " | ".join(r) + " |" for r in table], "",
        ]
    return chr(10).join(lines) + chr(10)


def render_from_saved_results(dataset: List[Dict]) -> str:
    """Rebuild the report text purely from the saved results JSON files."""

    def load(name: str) -> Optional[Dict]:
        path = RESULTS_DIR / name
        return json.loads(path.read_text(encoding="utf-8"))["metrics"] if path.exists() else None

    retrieval = load("retrieval_only.json")
    full = load("full.json")
    text = markdown_report(retrieval, full, dataset)
    heldout_retrieval = load("heldout_retrieval_only.json")
    if heldout_retrieval:
        text += heldout_report(
            load_dataset(HELDOUT_PATH, strict=False), heldout_retrieval, load("heldout_full.json")
        )
    return text + extra_sections(full, load("heldout_full.json"))


def track_run(args, dataset: List[Dict], retrieval: Dict, full: Optional[Dict], heldout_full: Optional[Dict]) -> None:
    """Log this evaluation to the local MLflow store (parameters + metrics); never changes any result file."""
    from backend.config import get_settings
    from backend.mlops.tracking import evaluation_metrics, evaluation_params, log_evaluation_run

    settings = get_settings()
    params = evaluation_params(
        settings, dataset=args.dataset.name, question_count=len(dataset), with_generation=bool(args.full)
    )
    metrics = evaluation_metrics(retrieval, full)
    if heldout_full:
        for key, value in evaluation_metrics(None, heldout_full).items():
            metrics[f"heldout_{key}"] = value
    run_id = log_evaluation_run(settings, params, metrics, run_name="full" if args.full else "retrieval-only")
    if run_id:
        print(f"Logged MLflow run {run_id} in {settings.get_resolved_mlflow_dir()}")


def main() -> None:
    args = parse_args()
    dataset = load_dataset(args.dataset)
    if args.render_only:
        REPORT_PATH.write_text(render_from_saved_results(dataset), encoding="utf-8")
        print(f"Rebuilt {REPORT_PATH} from saved results.")
        return
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

    temporary_directory = tempfile.mkdtemp(prefix="hr_evaluation_")
    engine = None
    try:
        engine, graph = build_temp_retriever(Path(temporary_directory))
        retrieval = evaluate_retrieval(dataset, engine, graph)
        retrieval_payload = {
            "mode": "retrieval-only",
            "dataset": str(args.dataset),
            "question_count": len(dataset),
            "metrics": retrieval,
        }
        with (RESULTS_DIR / "retrieval_only.json").open("w", encoding="utf-8") as output_file:
            json.dump(retrieval_payload, output_file, indent=2)

        full = None
        if args.full:
            full = run_full_evaluation(dataset, engine, graph)
            with (RESULTS_DIR / "full.json").open("w", encoding="utf-8") as output_file:
                json.dump({"mode": "full", "metrics": full}, output_file, indent=2)
        heldout_text = ""
        heldout_full = None
        if args.heldout:
            heldout_dataset = load_dataset(HELDOUT_PATH, strict=False)
            heldout_retrieval = evaluate_retrieval(heldout_dataset, engine, graph)
            with (RESULTS_DIR / "heldout_retrieval_only.json").open("w", encoding="utf-8") as output_file:
                json.dump({"mode": "heldout-retrieval-only", "metrics": heldout_retrieval}, output_file, indent=2)
            heldout_full = None
            if args.full:
                heldout_full = run_full_evaluation(heldout_dataset, engine, graph)
                with (RESULTS_DIR / "heldout_full.json").open("w", encoding="utf-8") as output_file:
                    json.dump({"mode": "heldout-full", "metrics": heldout_full}, output_file, indent=2)
            heldout_text = heldout_report(heldout_dataset, heldout_retrieval, heldout_full)
        if args.ragas:
            ragas = run_ragas(dataset, engine)
            with (RESULTS_DIR / "ragas.json").open("w", encoding="utf-8") as output_file:
                json.dump({"mode": "ragas", "metrics": ragas}, output_file, indent=2)
    finally:
        shutil.rmtree(temporary_directory, ignore_errors=True)

    track_run(args, dataset, retrieval, full, heldout_full)
    REPORT_PATH.write_text(
        markdown_report(retrieval, full, dataset) + heldout_text + extra_sections(full, heldout_full), encoding="utf-8"
    )
    print(json.dumps(retrieval_payload, indent=2))


if __name__ == "__main__":
    main()
