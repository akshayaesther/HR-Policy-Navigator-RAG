"""Evaluate the optional "fast mode" model (qwen2.5:3b-instruct) through the same shared pipeline.

The 3B model is NOT the default. It runs the same questions (original 30 and held-out 10), the same
retrieval, gate, prompt and key-fact checker as the default 7B evaluation; only the Ollama model name
changes. The 7B rows are read from the saved ``results/full.json`` / ``results/heldout_full.json``
(so run the full evaluation first). Writes ``results/fast_mode_3b.json``; the table in
``docs/prompt_and_latency.md`` is generated from it.

Run: python -m scripts.fast_mode_experiment
"""

import json
import shutil
import tempfile
from pathlib import Path
from typing import Dict, List

from backend.config import Settings
from backend.evaluation import evaluate as ev
from backend.generation.answer_generator import AnswerGenerator

SMALL_MODEL = "qwen2.5:3b-instruct"
OUTPUT_PATH = ev.RESULTS_DIR / "fast_mode_3b.json"
NOTE = (
    "Optional and **not the default**: `OLLAMA_MODEL=qwen2.5:3b-instruct` in `.env` switches to it. Same pipeline, gate, prompt "
    "(v6, grouping off) and mechanical key-fact checker as the 7B evaluation; only the model differs. Out-of-scope 'refused' counts "
    "the exact refusal sentence from the gate or the model. Latency is wall-clock per question including retrieval, "
    "non-streaming, on this CPU. Small samples (25 + 5 original, 5 + 5 held-out): differences of one question are within noise."
)


def summarize(label: str, model: str, metrics: Dict) -> Dict:
    questions: List[Dict] = metrics["hybrid+rerank_full"]["questions"]
    in_scope = [q for q in questions if q["type"] != "out-of-scope"]
    out_scope = [q for q in questions if q["type"] == "out-of-scope"]
    mean = lambda rows: round(sum(q["latency_ms"] for q in rows) / len(rows) / 1000, 1) if rows else None
    return {
        "model": model, "label": label,
        "in_scope_correct": f"{sum(q['answer_correct'] is True for q in in_scope)}/{len(in_scope)}",
        "out_of_scope_refused": f"{sum(q['refused'] for q in out_scope)}/{len(out_scope)}",
        "generation_errors": sum(bool(q.get("errored")) for q in questions),
        "in_scope_correct_before_refrigerator_fix": f"{ev.rescored_with(questions, ev.SUPERSEDED_KEY_FACTS)}/{len(in_scope)}",
        "avg_latency_s": mean(questions), "avg_in_scope_latency_s": mean(in_scope),
        "failed_in_scope": [q["question"] for q in in_scope if q["answer_correct"] is not True],
    }


def main() -> None:
    saved = {
        "original 30": json.loads((ev.RESULTS_DIR / "full.json").read_text(encoding="utf-8"))["metrics"],
        "held-out 10": json.loads((ev.RESULTS_DIR / "heldout_full.json").read_text(encoding="utf-8"))["metrics"],
    }
    datasets = {"original 30": ev.load_dataset(ev.DATASET_PATH),
                "held-out 10": ev.load_dataset(ev.HELDOUT_PATH, strict=False)}
    models: List[Dict] = []
    temp_dir = Path(tempfile.mkdtemp(prefix="hr_fast_"))
    try:
        engine, graph = ev.build_temp_retriever(temp_dir)
        generator = AnswerGenerator(Settings(ollama_model=SMALL_MODEL))
        for name, dataset in datasets.items():
            models.append(summarize(f"{name}, default", Settings().ollama_model, saved[name]))
            small = ev.run_full_evaluation(dataset, engine, graph, generator)
            models.append(summarize(f"{name}, fast mode", SMALL_MODEL, small))
            models[-1]["questions"] = small["hybrid+rerank_full"]["questions"]
            OUTPUT_PATH.write_text(json.dumps({"note": NOTE, "models": models}, indent=2), encoding="utf-8")
            print(json.dumps({k: v for k, v in models[-1].items() if k != "questions"}, indent=1), flush=True)
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
