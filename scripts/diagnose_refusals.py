"""Diagnose in-scope questions that the model refused although retrieval passed the gate.

For each such question this prints the exact chunks the model was shown (document, page,
version, graph-expanded or not), the real prompt token count reported by Ollama, whether
``as_of_date`` was passed, and whether every key fact of the expected answer appears in the
context, with the matching snippet. Each question is then classified:

  (a) answer NOT in the context  -> retrieval / graph / version problem
  (b) answer IS in the context   -> the model refused anyway (prompt problem)

Reads the refused questions from ``results/full.json`` (and ``heldout_full.json``) and
writes ``results/refusal_diagnosis.json``. Uses a temporary index; changes nothing.

Run: python -m scripts.diagnose_refusals
"""

import json
import re
import shutil
import tempfile
from datetime import date
from pathlib import Path
from typing import Dict, List

import httpx

from backend.config import Settings
from backend.evaluation import evaluate as ev
from backend.evaluation.answer_checker import contains_fact
from backend.generation.answer_generator import SYSTEM_PROMPT, AnswerGenerator
from backend.models.api import AskRequest
from backend.pipeline import run_ask_pipeline

OUTPUT_PATH = ev.RESULTS_DIR / "refusal_diagnosis.json"


def refused_in_scope(path: Path) -> List[str]:
    """In-scope questions refused although the best score passed the gate threshold."""
    if not path.exists():
        return []
    metrics = json.loads(path.read_text(encoding="utf-8"))["metrics"]["hybrid+rerank_full"]
    return [
        d["question"] for d in metrics["questions"]
        if d["type"] != "out-of-scope" and d["refused"] and d["best_reranker_score"] >= d["threshold"]
    ]


def prompt_tokens(settings: Settings, prompt: str) -> int:
    """Ask Ollama for the real prompt token count (generates a single token)."""
    response = httpx.post(
        f"{settings.ollama_base_url.rstrip('/')}/api/generate",
        json={"model": settings.ollama_model, "system": SYSTEM_PROMPT, "prompt": prompt,
              "stream": False, "options": {"num_predict": 1, "temperature": 0.0}},
        timeout=settings.ollama_request_timeout,
    )
    return int(response.json().get("prompt_eval_count", -1))


def snippet(text: str, fact: str) -> str:
    """Text around the first whole-word match of any alternative of ``fact``."""
    for alternative in fact.split("|"):
        match = re.search(r"(?<![\w])" + re.escape(alternative) + r"(?![\w])", text, re.I)
        if match:
            return " ".join(text[max(0, match.start() - 80): match.end() + 80].split())
    return ""


def main() -> None:
    settings = Settings()
    dataset = {i["question"]: i for i in ev.load_dataset(ev.DATASET_PATH)}
    dataset.update({i["question"]: i for i in ev.load_dataset(ev.HELDOUT_PATH, strict=False)})
    questions = refused_in_scope(ev.RESULTS_DIR / "full.json") + refused_in_scope(ev.RESULTS_DIR / "heldout_full.json")
    temp_dir = Path(tempfile.mkdtemp(prefix="hr_diagnose_"))
    report: List[Dict] = []
    # Token counts do not change when only the fact matching changes: reuse an earlier run's counts.
    cached = (
        {r["question"]: r["prompt_tokens"] for r in json.loads(OUTPUT_PATH.read_text(encoding="utf-8"))}
        if OUTPUT_PATH.exists() else {}
    )
    try:
        engine, graph = ev.build_temp_retriever(temp_dir)
        for question in questions:
            item = dataset[question]
            as_of = date.fromisoformat(item["as_of_date"]) if item.get("as_of_date") else None
            outcome = run_ask_pipeline(
                AskRequest(query=question, as_of_date=as_of), search_fn=engine.search,
                generator_factory=lambda: None, threshold=settings.relevance_score_threshold,
                graph=graph, generate=False,
            )
            facts = ev.KEY_FACTS.get(question, [])
            # What the model saw in the saved run: plain top-5 retrieval (no graph expansion).
            seen_in_run = engine.search(query=question, mode="hybrid_rerank", top_k=5, as_of_date=as_of)
            run_context = "\n".join(r.content for r in seen_in_run)
            found_in_run = {fact: contains_fact(run_context, fact) for fact in facts}
            # What /ask (and the evaluation after the refactor) sends: the shared pipeline.
            context = "\n".join(r.content for r in outcome.results)
            found = {fact: contains_fact(context, fact) for fact in facts}
            prompt = AnswerGenerator.build_prompt(question, outcome.results)
            record = {
                "question": question,
                "as_of_date_passed": as_of.isoformat() if as_of else None,
                "chunks": [
                    {"document": r.source, "page": r.page, "version": r.version,
                     "score": r.score, "graph_expanded": bool(r.metadata.get("graph_expanded"))}
                    for r in outcome.results
                ],
                "chunks_seen_in_saved_run": [(r.source, r.page, r.version) for r in seen_in_run],
                "facts_in_context_of_saved_run": found_in_run,
                "group_of_saved_run": "b: answer in context, model refused" if facts and all(found_in_run.values())
                else "a: answer not in context",
                "prompt_tokens": cached.get(question) or prompt_tokens(settings, prompt),
                "facts_in_context": found,
                "snippets": {fact: snippet(context, fact) for fact in facts if found[fact]},
                "group": "b: answer in context, model refused" if facts and all(found.values())
                else "a: answer not in context",
            }
            report.append(record)
            print(f"\n[saved run: {record['group_of_saved_run']} | /ask pipeline now: {record['group']}] {question}"
                  f"\n  as_of_date: {record['as_of_date_passed']}  prompt tokens (pipeline prompt): {record['prompt_tokens']}"
                  f"\n  chunks seen in saved run: {record['chunks_seen_in_saved_run']}")
            for chunk in record["chunks"]:
                flag = " (graph-expanded)" if chunk["graph_expanded"] else ""
                print(f"  - {chunk['document']} p{chunk['page']} v{chunk['version']} score {chunk['score']}{flag}")
            for fact, ok in found.items():
                print(f"  fact {fact!r}: {'IN context' if ok else 'MISSING'}  {record['snippets'].get(fact, '')}")
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
    OUTPUT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nWrote {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
