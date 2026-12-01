"""Collect per-question retrieval signals used to analyse the refusal threshold.

Builds the same temporary Chroma/BM25 index as the evaluation (the real
vectorstore is never touched), runs every question in the original and held-out
datasets through hybrid+rerank, and writes ``results/gate_signals.json``.
``scripts/generate_threshold_tables.py`` turns that file into the docs tables.

Run: python -m scripts.collect_gate_signals
"""

import json
import re
import shutil
import tempfile
from datetime import date
from pathlib import Path
from typing import Dict, List

from backend.evaluation import evaluate as ev

STOPWORDS = set(
    "a an the of is are was were do does did what which who how when to for in on at by "
    "with and or be it its this that from as if my their there any".split()
)
OUTPUT_PATH = ev.RESULTS_DIR / "gate_signals.json"


def tokens(text: str) -> List[str]:
    """Lowercase alphanumeric tokens without stopwords."""
    return [t for t in re.findall(r"[a-z0-9$]+", text.lower()) if t not in STOPWORDS]


def collect(engine, dataset_name: str, dataset: List[Dict]) -> List[Dict]:
    """Return one signal record per question."""
    records = []
    for item in dataset:
        as_of = date.fromisoformat(item["as_of_date"]) if item.get("as_of_date") else None
        results = engine.search(item["question"], mode="hybrid_rerank", top_k=5, as_of_date=as_of)
        filters = engine._combine_filters(None, engine._policy_version_filter(as_of))
        dense = engine.vector_store.search(item["question"], k=20, filters=filters)
        bm25 = engine.bm25_index.search(item["question"], k=20, filters=filters)
        query_terms = set(tokens(item["question"]))
        coverage = max(
            (len(query_terms & set(tokens(r.content))) / len(query_terms) for r in results),
            default=0.0,
        ) if query_terms else 0.0
        in_scope = item["type"] != "out-of-scope"
        records.append({
            "dataset": dataset_name,
            "question": item["question"],
            "type": item["type"],
            "in_scope": in_scope,
            "best": max((r.score for r in results), default=None),
            "dense_best": max((r.score for r in dense), default=0.0),
            "bm25_best": max((r.score for r in bm25), default=0.0),
            "cov_best": coverage,
            "hit": ev.hit_pass(results, item)[0] if in_scope else None,
        })
    return records


def main() -> None:
    temp_dir = Path(tempfile.mkdtemp(prefix="hr_gate_signals_"))
    try:
        engine, _ = ev.build_temp_retriever(temp_dir)
        records = collect(engine, "original", ev.load_dataset(ev.DATASET_PATH))
        records += collect(engine, "heldout", ev.load_dataset(ev.HELDOUT_PATH, strict=False))
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
    ev.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(records, indent=2), encoding="utf-8")
    print(f"Wrote {len(records)} records to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
