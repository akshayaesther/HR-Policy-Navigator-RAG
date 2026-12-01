"""Try grouping the context by document (short source label each, question last) for the
cross-document questions the model refused, and check nothing else regresses.

Question sets (all from the original 30 / held-out OOS; nothing here tunes on held-out in-scope):
  cross        the 2 cross-document questions that fail with the flat v6 layout
  in_scope_16  the 25 in-scope originals minus the 9 the model refused in the diagnosis
  out_of_scope the 5 original + 5 held-out out-of-scope questions (retrieval gate OFF, so the
               model alone must refuse)

Each call uses the same retrieval the /ask pipeline does; only the prompt layout changes.
Results append to ``results/grouping_experiment.json`` after every call (resumable).

Run: python -m scripts.grouping_experiment
"""

import json
import shutil
import tempfile
from datetime import date
from pathlib import Path
from typing import Dict, List

from backend.evaluation import evaluate as ev
from backend.evaluation.answer_checker import check_answer
from backend.generation.answer_generator import AnswerGenerator
from backend.generation.citation_validator import validate_citations
from backend.generation.prompts import CLEAR_CITATION_PROMPT, REFUSAL_RESPONSE
from backend.config import Settings
from backend.models.api import AskRequest
from backend.pipeline import run_ask_pipeline
from scripts.prompt_experiment import DIAGNOSIS_PATH, GATE_OFF, call_model

OUTPUT_PATH = ev.RESULTS_DIR / "grouping_experiment.json"
CROSS = (
    "Do work-from-home days reduce annual leave balance?",
    "Which policy governs pre-approved leave during scheduled remote days?",
)


def question_sets() -> List[Dict]:
    original = ev.load_dataset(ev.DATASET_PATH)
    heldout = ev.load_dataset(ev.HELDOUT_PATH, strict=False)
    refused = {r["question"] for r in json.loads(DIAGNOSIS_PATH.read_text(encoding="utf-8"))}
    sets = [{"item": i, "role": "cross"} for i in original if i["question"] in CROSS]
    sets += [{"item": i, "role": "in_scope_16"} for i in original
             if i["type"] != "out-of-scope" and i["question"] not in refused]
    sets += [{"item": i, "role": "out_of_scope"} for i in original + heldout if i["type"] == "out-of-scope"]
    return sets


def main() -> None:
    settings = Settings()
    done = json.loads(OUTPUT_PATH.read_text(encoding="utf-8")) if OUTPUT_PATH.exists() else []
    finished = {r["question"] for r in done}
    temp_dir = Path(tempfile.mkdtemp(prefix="hr_group_"))
    try:
        engine, graph = ev.build_temp_retriever(temp_dir)
        for entry in question_sets():
            item = entry["item"]
            if item["question"] in finished:
                continue
            as_of = date.fromisoformat(item["as_of_date"]) if item.get("as_of_date") else None
            outcome = run_ask_pipeline(
                AskRequest(query=item["question"], as_of_date=as_of), search_fn=engine.search,
                generator_factory=lambda: None, threshold=GATE_OFF, graph=graph, generate=False,
            )
            prompt = AnswerGenerator.build_prompt(item["question"], outcome.results, group_by_document=True)
            call = call_model(settings, CLEAR_CITATION_PROMPT, prompt)
            answer = call["answer"]
            refused = answer == REFUSAL_RESPONSE
            out_of_scope = item["type"] == "out-of-scope"
            correct = refused if out_of_scope else check_answer(answer, ev.KEY_FACTS.get(item["question"], []))
            check = validate_citations(answer, outcome.results)
            done.append({
                "role": entry["role"], "question": item["question"], "correct": bool(correct),
                "refused": refused, "citations_valid": check.valid, "citation_problems": check.problems,
                "documents_in_context": sorted({r.source for r in outcome.results}),
                "answer": answer, **call,
            })
            OUTPUT_PATH.write_text(json.dumps(done, indent=2), encoding="utf-8")
            print(f"{'OK ' if correct else 'BAD'} {entry['role']:12} {call['seconds']:6.1f}s "
                  f"cites_ok={check.valid} | {item['question'][:60]} || {answer[:100]!r}", flush=True)
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
