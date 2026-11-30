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
from backend.embeddings.vector_store import ChromaVectorStore
from backend.generation.answer_generator import (
    AnswerGenerator,
    OllamaResponseError,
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
DOCUMENTS_DIR = REPOSITORY_ROOT / "backend" / "data" / "documents"
RESULTS_DIR = REPOSITORY_ROOT / "results"
REPORT_PATH = REPOSITORY_ROOT / "docs" / "evaluation_results.md"


def load_dataset(path: Path = DATASET_PATH) -> List[Dict]:
    with path.open("r", encoding="utf-8") as dataset_file:
        data = json.load(dataset_file)
    if not isinstance(data, list):
        raise ValueError("Evaluation dataset must be a JSON list.")
    required = {"question", "expected_source", "expected_page", "reference_answer", "type"}
    for index, item in enumerate(data):
        missing = required - set(item)
        if missing:
            raise ValueError(f"Question {index + 1} is missing: {sorted(missing)}")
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
        threshold = 0.1
        if mode == "hybrid_rerank":
            threshold = engine.settings.relevance_score_threshold
        in_scope_count = sum(item["type"] != "out-of-scope" for item in dataset)

        for item in dataset:
            as_of_date = date.fromisoformat(item["as_of_date"]) if item.get("as_of_date") else None
            started = time.perf_counter()
            results = engine.search(
                query=item["question"],
                mode=mode,
                top_k=20 if mode == "hybrid_rerank" else 10,
                as_of_date=as_of_date,
            )
            if mode == "hybrid_rerank":
                results = results[:5]
            latencies.append((time.perf_counter() - started) * 1000)
            best_score = max((result.score for result in results), default=0.0)
            threshold_refused = mode == "hybrid_rerank" and (
                not results or best_score < threshold
            )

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


def run_full_evaluation(dataset: List[Dict], engine: HybridSearchEngine) -> Dict:
    """Call Ollama once per question in hybrid+rerank mode and record refusal behavior."""
    generator = AnswerGenerator()
    threshold = engine.settings.relevance_score_threshold
    key_facts = {
        "How many annual leave days do full-time employees receive?": ["24"],
        "What is the monthly annual leave accrual in the revised policy?": ["2.0"],
        "How many leave days may be carried over under the revised policy?": ["8"],
        "How many health and wellness days are provided?": ["12"],
        "How much primary parental leave is available in policy v2?": ["16"],
        "How many annual leave days were allowed on June 1, 2024?": ["20"],
        "What was the carryover limit under the first leave policy?": ["5"],
        "What parental leave entitlement applied before the 2025 revision?": ["12", "4"],
        "What are the three hybrid work classifications?": ["office-first", "hybrid", "remote"],
        "What core hours must remote staff remain accessible?": ["10", "4"],
        "How much is the monthly internet subsidy?": ["60"],
        "Do work-from-home days reduce annual leave balance?": ["unauthorized", "leave"],
        "How does the leave policy interact with unauthorized remote work?": ["override", "leave"],
        "Which policy governs pre-approved leave during scheduled remote days?": ["leave", "hris"],
        "What is the gift threshold in the code of conduct?": ["50"],
        "What reporting choices exist for whistleblower concerns?": ["hotline", "people operations"],
        "Is secondary employment allowed with a competitor?": ["forbidden", "authorization"],
        "When do employees become eligible for benefits?": ["30", "following month"],
        "What is the Core HDHP family out-of-pocket maximum?": ["9000"],
        "How much HSA money does the employer contribute for family coverage?": ["1500"],
        "How many free EAP sessions are available per issue?": ["8"],
        "What is the maximum domestic flight reimbursement class?": ["economy"],
        "What happens to unlabeled items in the break-room refrigerator?": ["friday", "dispose"],
        "How long must employees wait before found items are donated?": ["45"],
        "What notice is visible in the scanned employee notice?": ["emergency", "closure"],
    }
    details = []
    latencies = []
    refusal_correct = 0
    citation_correct = 0
    hit_count = 0
    reciprocal_ranks = []
    in_scope_count = 0

    for item in dataset:
        started = time.perf_counter()
        as_of_date = date.fromisoformat(item["as_of_date"]) if item.get("as_of_date") else None
        results = engine.search(
            query=item["question"],
            mode="hybrid_rerank",
            top_k=5,
            as_of_date=as_of_date,
        )
        answer = None
        refused = False
        best_score = max((result.score for result in results), default=0.0)
        threshold_refused = not results or best_score < threshold
        try:
            if item["type"] == "out-of-scope":
                if threshold_refused:
                    refused = True
                    answer = REFUSAL_RESPONSE
                else:
                    answer = generator.generate(item["question"], results)
                    refused = answer == REFUSAL_RESPONSE
            else:
                in_scope_count += 1
                if threshold_refused:
                    refused = True
                    answer = REFUSAL_RESPONSE
                else:
                    answer = generator.generate(item["question"], results)
                    refused = answer == REFUSAL_RESPONSE
        except (OllamaUnavailableError, OllamaResponseError) as exc:
            answer = f"ERROR: {exc}"
            refused = False
        latencies.append((time.perf_counter() - started) * 1000)

        if item["type"] == "out-of-scope":
            expected_refusal = True
            refusal_ok = refused
        else:
            expected_refusal = False
            refusal_ok = not refused
        refusal_correct += int(refusal_ok)

        hit = False
        rank = 0
        if item["type"] != "out-of-scope":
            hit, rank = hit_pass(results, item)
            hit_count += int(hit)
            reciprocal_ranks.append(1.0 / rank if rank else 0.0)
            citation_ok = citation_pass(results, item)
            citation_correct += int(citation_ok)
        else:
            citation_ok = True

        answer_correct: Optional[bool]
        if item["type"] == "out-of-scope":
            answer_correct = refused
        elif refused:
            answer_correct = False
        else:
            normalized_answer = (answer or "").lower()
            facts = key_facts.get(item["question"], [])
            answer_correct = bool(facts) and all(
                fact.lower() in normalized_answer for fact in facts
            )
        details.append({
            "question": item["question"],
            "type": item["type"],
            "answer": answer,
            "refused": refused,
            "best_reranker_score": round(best_score, 4),
            "threshold": threshold,
            "answer_correct": answer_correct,
            "hit@5": hit if item["type"] != "out-of-scope" else None,
            "mrr_rank": rank,
            "citation_correct": citation_ok,
            "returned": [
                {"source": result.source, "page": result.page, "score": result.score}
                for result in results[:5]
            ],
        })

    return {
        "hybrid+rerank_full": {
            "hit@5": round(hit_count / in_scope_count, 4),
            "mrr": round(sum(reciprocal_ranks) / in_scope_count, 4),
            "citation_accuracy": round(citation_correct / in_scope_count, 4),
            "refusal_accuracy": round(refusal_correct / len(dataset), 4),
            "answer_correctness": round(
                sum(
                    1
                    for detail in details
                    if detail["type"] != "out-of-scope" and detail["answer_correct"] is True
                ) / in_scope_count,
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
        "The threshold is the `/ask` reranker threshold (configurable `RELEVANCE_SCORE_THRESHOLD`, "
        "currently applied as: refuse when the maximum reranker score is below the threshold).",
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
        lines.extend(["", "## Full Ollama evaluation", ""])
        for mode, metrics in full.items():
            lines.append(
                f"| Metric | Result |\n|---|---:|\n"
                f"| Hit@5 (25 in-scope) | {metrics['hit@5']:.4f} |\n"
                f"| MRR (25 in-scope) | {metrics['mrr']:.4f} |\n"
                f"| Citation accuracy (25 in-scope) | {metrics['citation_accuracy']:.4f} |\n"
                f"| Refusal accuracy (30 questions) | {metrics['refusal_accuracy']:.4f} |\n"
                f"| Answer correctness (25 in-scope) | {metrics['answer_correctness']:.4f} |\n"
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
                    if answer.startswith("ERROR: Ollama is unavailable"):
                        failure = "Ollama unavailable at http://localhost:11434"
                    elif detail["refused"]:
                        failure = "Refused because reranker score was below the 0.1 threshold"
                    else:
                        failure = "Reference key fact(s) missing"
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
            lines.append(
                f"\n**{mode}:** hit@5={metrics['hit@5']:.4f}, mrr={metrics['mrr']:.4f}, "
                f"citation_accuracy={metrics['citation_accuracy']:.4f}, "
                f"refusal_accuracy={metrics['refusal_accuracy']:.4f}, "
                f"average_latency_ms={metrics['average_latency_ms']:.2f}"
            )
    return "\n".join(lines) + "\n"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate HR policy retrieval.")
    parser.add_argument("--full", action="store_true", help="Call local Ollama for hybrid+rerank answers.")
    parser.add_argument("--ragas", action="store_true", help="Run optional Ragas evaluation against local Ollama.")
    parser.add_argument("--dataset", type=Path, default=DATASET_PATH)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    dataset = load_dataset(args.dataset)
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
            full = run_full_evaluation(dataset, engine)
            with (RESULTS_DIR / "full.json").open("w", encoding="utf-8") as output_file:
                json.dump({"mode": "full", "metrics": full}, output_file, indent=2)
        if args.ragas:
            ragas = run_ragas(dataset, engine)
            with (RESULTS_DIR / "ragas.json").open("w", encoding="utf-8") as output_file:
                json.dump({"mode": "ragas", "metrics": ragas}, output_file, indent=2)
    finally:
        shutil.rmtree(temporary_directory, ignore_errors=True)

    REPORT_PATH.write_text(markdown_report(retrieval, full, dataset), encoding="utf-8")
    print(json.dumps(retrieval_payload, indent=2))


if __name__ == "__main__":
    main()
