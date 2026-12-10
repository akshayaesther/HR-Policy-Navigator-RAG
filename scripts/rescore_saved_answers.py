"""Re-score the saved answers with the stricter checker; no model is called.

Reads ``results/full.json`` and ``results/heldout_full.json`` and writes only
``results/stricter_checker.json``.

    python -m scripts.rescore_saved_answers
"""

import json
from pathlib import Path
from typing import Dict, List

from backend.evaluation.answer_checker import answer_problems, check_facts
from backend.evaluation.answer_rules import ANSWER_RULES
from backend.evaluation.evaluate import KEY_FACTS, RESULTS_DIR

SOURCES = {"original_30": "full.json", "heldout_10": "heldout_full.json"}
OUTPUT_NAME = "stricter_checker.json"


def rescore(questions: List[Dict]) -> Dict:
    """Old and stricter in-scope scores for one saved run, with every question that changes."""
    in_scope = [q for q in questions if q["type"] != "out-of-scope"]
    saved = old = new = 0
    changed = []
    for question in in_scope:
        text = question["question"]
        answered = not (question["refused"] or question.get("errored"))
        facts = KEY_FACTS.get(text, [])
        presence = answered and check_facts(question["answer"], facts)
        problems = (
            answer_problems(question["answer"], facts, ANSWER_RULES.get(text)) if presence else []
        )
        strict = presence and not problems
        saved += question["answer_correct"] is True
        old += presence
        new += strict
        if strict != (question["answer_correct"] is True):
            changed.append({
                "question": text,
                "saved_verdict": question["answer_correct"],
                "stricter_verdict": strict,
                "reasons": problems,
                "answer": question["answer"],
            })
    return {
        "in_scope": len(in_scope),
        "saved_correct": saved,
        "presence_only_correct": old,
        "stricter_correct": new,
        "changed": changed,
    }


def main(results_dir: Path = RESULTS_DIR) -> Dict:
    report: Dict = {"note": "Saved answers re-scored; original result files are unchanged."}
    for label, name in SOURCES.items():
        run = json.loads((results_dir / name).read_text(encoding="utf-8"))
        report[label] = {"source": f"results/{name}", **rescore(run["metrics"]["hybrid+rerank_full"]["questions"])}
    (results_dir / OUTPUT_NAME).write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    for label, scores in main().items():
        if label == "note":
            continue
        print(f"{label}: saved {scores['saved_correct']}/{scores['in_scope']}, "
              f"stricter {scores['stricter_correct']}/{scores['in_scope']}")
        for item in scores["changed"]:
            print(f"  - {item['question']}: {'; '.join(item['reasons'])}")
