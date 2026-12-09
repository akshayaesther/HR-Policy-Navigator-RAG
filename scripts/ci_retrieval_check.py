"""CI quality gate: retrieval-only evaluation on the sample documents, no LLM and no Ollama.

Builds a throw-away index from backend/data/documents, runs the original 30 questions through the
retrieval modes and fails (exit code 1) when hybrid+rerank Hit@5 or MRR is below the minimums in
config (CI_MIN_HIT_AT_5, CI_MIN_MRR). Writes nothing into results/ or docs/.

Run: python -m scripts.ci_retrieval_check [--track]
"""

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

from backend.config import get_settings
from backend.evaluation import evaluate as ev
from backend.mlops.quality_gate import GATED_MODE, check_thresholds
from backend.mlops.tracking import evaluation_metrics, evaluation_params, log_evaluation_run


def main() -> int:
    parser = argparse.ArgumentParser(description="Retrieval-only quality gate for CI.")
    parser.add_argument("--track", action="store_true", help="Also log the run to the local MLflow store.")
    args = parser.parse_args()
    settings = get_settings()
    dataset = ev.load_dataset(ev.DATASET_PATH)

    temp_dir = Path(tempfile.mkdtemp(prefix="hr_ci_"))
    try:
        engine, graph = ev.build_temp_retriever(temp_dir)
        retrieval = ev.evaluate_retrieval(dataset, engine, graph)
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

    print(f"{'mode':<16}{'Hit@5':>8}{'MRR':>8}")
    for mode, values in retrieval.items():
        print(f"{mode:<16}{values['hit@5']:>8}{values['mrr']:>8}")
    print(f"\nMinimums for {GATED_MODE}: Hit@5 >= {settings.ci_min_hit_at_5}, MRR >= {settings.ci_min_mrr}")

    if args.track:
        params = evaluation_params(settings, dataset=ev.DATASET_PATH.name, question_count=len(dataset), with_generation=False)
        run_id = log_evaluation_run(settings, params, evaluation_metrics(retrieval), run_name="ci-retrieval-check")
        print(f"MLflow run: {run_id}")

    failures = check_thresholds(retrieval, settings)
    for message in failures:
        print(f"FAIL: {message}")
    print("PASS" if not failures else "FAILED")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
