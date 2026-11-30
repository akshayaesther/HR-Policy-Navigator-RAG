"""Compare system prompts on the questions the model wrongly refused (tune) and validate on held-out.

Stages (kept separate so the held-out set is only run for the prompts chosen on the tuning set):
  --stage tune      original in-scope questions the model refused although the answer was in the
                    context (group b, from results/refusal_diagnosis.json) + the 5 original
                    out-of-scope questions
  --stage validate  all 10 held-out questions (5 in-scope, 5 out-of-scope)

Every question is sent to the model with the context the /ask pipeline would send (versions,
as_of_date, graph expansion). The retrieval gate is deliberately switched off here so the
out-of-scope questions reach the model: that measures whether a looser prompt would answer
things it should refuse. Temperature is 0 (Settings default). Results are appended to
``results/prompt_experiment.json`` after every call.

Run: python -m scripts.prompt_experiment --stage tune --variants v1_clear,v2_clear_citation,v3_clear_examples
"""

import argparse
import json
import shutil
import tempfile
import time
from datetime import date
from pathlib import Path
from typing import Dict, List

import httpx

from backend.config import Settings
from backend.evaluation import evaluate as ev
from backend.evaluation.answer_checker import check_answer
from backend.generation.answer_generator import AnswerGenerator
from backend.generation.prompts import PROMPT_VARIANTS, REFUSAL_RESPONSE
from backend.models.api import AskRequest
from backend.pipeline import run_ask_pipeline

# Exploratory structural variants: same wording as an existing prompt, different prompt layout.
STRUCTURAL = {
    "v4_question_last": {"system": "v3_clear_examples", "question_last": True, "top_n": None},
    "v5_question_last_top3": {"system": "v3_clear_examples", "question_last": True, "top_n": 3},
    # Ablation without the fictional examples (one v4 answer cited the example's fake document).
    "v6_no_examples_question_last": {"system": "v2_clear_citation", "question_last": True, "top_n": None},
    "v7_no_examples_question_last_top3": {"system": "v2_clear_citation", "question_last": True, "top_n": 3},
}
OUTPUT_PATH = ev.RESULTS_DIR / "prompt_experiment.json"
DIAGNOSIS_PATH = ev.RESULTS_DIR / "refusal_diagnosis.json"
GATE_OFF = -1e9


def question_sets(stage: str) -> List[Dict]:
    """Return [{item, role}] for the requested stage."""
    original = ev.load_dataset(ev.DATASET_PATH)
    heldout = ev.load_dataset(ev.HELDOUT_PATH, strict=False)
    if stage == "tune":
        refused = {r["question"] for r in json.loads(DIAGNOSIS_PATH.read_text(encoding="utf-8"))}
        sets = [{"item": i, "role": "tune_in_scope_refused"} for i in original
                if i["question"] in refused and i["type"] != "out-of-scope"]
        sets += [{"item": i, "role": "tune_out_of_scope"} for i in original if i["type"] == "out-of-scope"]
        return sets
    return [
        {"item": i, "role": "heldout_out_of_scope" if i["type"] == "out-of-scope" else "heldout_in_scope"}
        for i in heldout
    ]


def call_model(settings: Settings, system: str, prompt: str) -> Dict:
    started = time.perf_counter()
    data = httpx.post(
        f"{settings.ollama_base_url.rstrip('/')}/api/generate",
        json={"model": settings.ollama_model, "system": system, "prompt": prompt, "stream": False,
              "options": {"temperature": 0.0}},
        timeout=settings.ollama_request_timeout,
    ).json()
    return {
        "answer": data.get("response", "").strip(),
        "seconds": round(time.perf_counter() - started, 1),
        "prompt_tokens": data.get("prompt_eval_count"),
        "output_tokens": data.get("eval_count"),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=("tune", "validate"), required=True)
    parser.add_argument("--variants", required=True, help="comma-separated names from PROMPT_VARIANTS or STRUCTURAL")
    parser.add_argument("--skip-oos", action="store_true", help="exploratory run: skip out-of-scope questions")
    parser.add_argument("--oos-only", action="store_true", help="only the out-of-scope questions of the stage")
    args = parser.parse_args()
    variants = args.variants.split(",")
    settings = Settings()
    results = json.loads(OUTPUT_PATH.read_text(encoding="utf-8")) if OUTPUT_PATH.exists() else []

    temp_dir = Path(tempfile.mkdtemp(prefix="hr_prompt_"))
    try:
        engine, graph = ev.build_temp_retriever(temp_dir)
        contexts = {}
        for entry in question_sets(args.stage):
            item = entry["item"]
            as_of = date.fromisoformat(item["as_of_date"]) if item.get("as_of_date") else None
            outcome = run_ask_pipeline(
                AskRequest(query=item["question"], as_of_date=as_of), search_fn=engine.search,
                generator_factory=lambda: None, threshold=GATE_OFF, graph=graph, generate=False,
            )
            contexts[item["question"]] = (entry, outcome.results)
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

    for variant in variants:
        layout = STRUCTURAL.get(variant, {"system": variant, "question_last": False, "top_n": None})
        system = PROMPT_VARIANTS[layout["system"]]
        for question, (entry, chunks) in contexts.items():
            out_of_scope = entry["item"]["type"] == "out-of-scope"
            if out_of_scope and args.skip_oos:
                continue
            if args.oos_only and not out_of_scope:
                continue
            used = chunks[: layout["top_n"]] if layout["top_n"] else chunks
            prompt = AnswerGenerator.build_prompt(question, used, question_last=layout["question_last"])
            call = call_model(settings, system, prompt)
            answer = call["answer"]
            refused = answer == REFUSAL_RESPONSE
            mixed = REFUSAL_RESPONSE in answer and not refused
            facts = ev.KEY_FACTS.get(question, [])
            record = {
                "stage": args.stage, "variant": variant, "role": entry["role"], "question": question,
                "refused_exactly": refused, "mixed_refusal_and_answer": mixed,
                "correct": (refused if out_of_scope else check_answer(answer, facts)),
                **call,
            }
            results.append(record)
            OUTPUT_PATH.write_text(json.dumps(results, indent=2), encoding="utf-8")
            verdict = "OK " if record["correct"] else "BAD"
            print(f"{verdict} {variant:18} {entry['role']:22} {call['seconds']:6.1f}s refused={refused} | {question[:55]} || {answer[:110]!r}", flush=True)


if __name__ == "__main__":
    main()
