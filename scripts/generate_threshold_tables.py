"""Generate every table in docs/refusal_threshold.md from results/gate_signals.json.

Nothing here is typed by hand: tables and the key-number list are recomputed from
the saved signals and spliced between ``<!-- BEGIN:name -->`` / ``<!-- END:name -->``
markers in the document.

Run: python -m scripts.generate_threshold_tables
"""

import json
import math
import re
from pathlib import Path
from typing import Callable, Dict, List

from backend.config import Settings

ROOT = Path(__file__).resolve().parents[1]
SIGNALS_PATH = ROOT / "results" / "gate_signals.json"
DOC_PATH = ROOT / "docs" / "refusal_threshold.md"
OLD_THRESHOLD = 0.1


def load_records() -> Dict[str, List[Dict]]:
    records = json.loads(SIGNALS_PATH.read_text(encoding="utf-8"))
    return {
        name: [r for r in records if r["dataset"] == name]
        for name in ("original", "heldout")
    }


def is_wrong(refused: bool, record: Dict) -> bool:
    """A decision is wrong when it refuses in-scope or answers out-of-scope."""
    return refused == record["in_scope"]


def accuracy(rows: List[Dict], decide_refuse: Callable[[Dict], bool]) -> int:
    return sum(not is_wrong(decide_refuse(r), r) for r in rows)


def score_table(rows: List[Dict], threshold: float) -> str:
    lines = [
        f"| # | Best reranker score | Scope | Type | Old gate ({OLD_THRESHOLD}) | New gate ({threshold}) | Question |",
        "|---:|---:|---|---|---|---|---|",
    ]
    for rank, row in enumerate(sorted(rows, key=lambda r: -r["best"]), start=1):
        cells = []
        for limit in (OLD_THRESHOLD, threshold):
            refused = row["best"] < limit
            cells.append(("refuse" if refused else "answer") + (" ✗" if is_wrong(refused, row) else ""))
        scope = "in-scope" if row["in_scope"] else "out-of-scope"
        lines.append(
            f"| {rank} | {row['best']:.4f} | {scope} | {row['type']} | {cells[0]} | {cells[1]} | {row['question']} |"
        )
    return "\n".join(lines)


def key_numbers(original: List[Dict], heldout: List[Dict], threshold: float) -> str:
    def extremes(rows: List[Dict]) -> Dict[str, float]:
        inside = [r["best"] for r in rows if r["in_scope"]]
        outside = [r["best"] for r in rows if not r["in_scope"]]
        return {"in_min": min(inside), "out_max": max(outside), "max_all": max(inside + outside)}

    tuning = [r for r in original if r["type"] != "scanned"]
    scanned = [r for r in original if r["type"] == "scanned"]
    tune = extremes(tuning)
    full = extremes(original)
    held = extremes(heldout)
    midpoint = (tune["in_min"] + tune["out_max"]) / 2
    nearest_out = tune["out_max"]
    nearest_in = tune["in_min"]
    in_min_row = min((r for r in tuning if r["in_scope"]), key=lambda r: r["best"])
    out_max_row = max((r for r in tuning if not r["in_scope"]), key=lambda r: r["best"])
    lines = [
        "| Quantity | Original 30 | Held-out 10 |",
        "|---|---:|---:|",
        f"| Highest out-of-scope score | {full['out_max']:.4f} ({out_max_row['question']}) | {held['out_max']:.4f} |",
        f"| Lowest in-scope score (all questions) | {full['in_min']:.4f} (scanned-notice question) | {held['in_min']:.4f} |",
        f"| Lowest in-scope score excluding the scanned question | {tune['in_min']:.4f} ({in_min_row['question']}) | {held['in_min']:.4f} |",
        f"| Gap (lowest in-scope minus highest out-of-scope, excluding scanned) | {tune['in_min'] - tune['out_max']:.4f} | {held['in_min'] - held['out_max']:.4f} |",
        f"| Overlap when the scanned question is included | {tune['out_max'] - full['in_min']:.4f} | none |",
        f"| Midpoint of the gap | {midpoint:.4f} | n/a |",
        f"| Configured threshold (config default) | {threshold} | {threshold} |",
        f"| Margin to nearest out-of-scope score | {threshold - nearest_out:.4f} | {threshold - held['out_max']:.4f} |",
        f"| Margin to nearest in-scope score | {nearest_in - threshold:.4f} | {held['in_min'] - threshold:.4f} |",
        f"| Questions used to set the threshold | {len(tuning)} of {len(original)} (scanned: {len(scanned)} left out) | 0 |",
    ]
    return "\n".join(lines)


def best_single_threshold(rows: List[Dict], key: str) -> float:
    values = sorted({r[key] for r in rows})
    candidates = [(a + b) / 2 for a, b in zip(values, values[1:])]
    scored = [(accuracy(rows, lambda r, t=t: r[key] < t), t) for t in candidates]
    top = max(s for s, _ in scored)
    tied = [t for s, t in scored if s == top]
    return tied[len(tied) // 2]


def alternatives_table(original: List[Dict], heldout: List[Dict], threshold: float) -> str:
    rules: List[tuple] = [
        (f"Old: reranker logit >= {OLD_THRESHOLD}", lambda r: r["best"] < OLD_THRESHOLD, "Wrongly refuses in-scope questions."),
        (f"**Reranker logit >= {threshold} (chosen)**", lambda r: r["best"] < threshold, "Only original miss is the scanned notice (a false refusal)."),
        ("Reranker logit >= -7.8 (lenient)", lambda r: r["best"] < -7.8, "Still refuses the scanned notice and admits the home-address question."),
        (
            f"Sigmoid(score) >= {1 / (1 + math.exp(-threshold)):.4f}",
            lambda r: 1 / (1 + math.exp(-r["best"])) < 1 / (1 + math.exp(-threshold)),
            "Same decisions as the raw threshold: sigmoid is monotonic, so it cannot fix an overlap.",
        ),
    ]
    for label, key in (
        ("Best BM25 score", "bm25_best"),
        ("Best dense similarity", "dense_best"),
        ("Query-term coverage of best chunk", "cov_best"),
    ):
        limit = best_single_threshold(original, key)
        rules.append((
            f"{label} >= {limit:.3f} (tuned on original 30)",
            lambda r, k=key, t=limit: r[k] < t,
            "Single lexical or dense signal; threshold tuned on the original 30 only.",
        ))
    rules.append((
        f"Logit >= {threshold} OR (logit >= -9 AND BM25 >= 14 AND coverage >= 0.25)",
        lambda r: not (r["best"] >= threshold or (r["best"] >= -9 and r["bm25_best"] >= 14 and r["cov_best"] >= 0.25)),
        "Rejected as overfitting: the extra clause was written after seeing the scanned question's values.",
    ))
    lines = [
        "| Gate | Original 30 | Held-out 10 | Note |",
        "|---|---:|---:|---|",
    ]
    for label, refuse, note in rules:
        lines.append(f"| {label} | {accuracy(original, refuse)}/30 | {accuracy(heldout, refuse)}/10 | {note} |")
    lines.append(
        "| Model's own refusal as a second gate | n/a | n/a | Already in place (system prompt plus exact-reply check); "
        "a safety net for answers that pass the retrieval gate, not a substitute. Measured in the full Ollama evaluation. |"
    )
    return "\n".join(lines)


def ocr_table() -> str:
    """Table of OCR variants from results/ocr_experiment.json (empty note if not run)."""
    path = ROOT / "results" / "ocr_experiment.json"
    if not path.exists():
        return "_Run `python -m scripts.ocr_experiment` to generate this table._"
    variants = json.loads(path.read_text(encoding="utf-8"))["variants"]
    lines = [
        "| Render dpi | Grayscale + auto-contrast | Words | Avg word length | Words > 18 chars | Page 1 score | Best page score |",
        "|---:|---|---:|---:|---:|---:|---:|",
    ]
    for v in variants:
        lines.append(
            f"| {v['dpi']} | {('yes' if v['preprocess'] else 'no') if isinstance(v['preprocess'], bool) else v['preprocess']} | {v['words']} | {v['avg_word_length']} | "
            f"{v['words_over_18_chars']} | {v['page1_score']:.4f} | {v['best_page_score']:.4f} |"
        )
    return "\n".join(lines)


def replace_block(text: str, name: str, body: str) -> str:
    pattern = re.compile(rf"(<!-- BEGIN:{name} -->)(.*?)(<!-- END:{name} -->)", re.S)
    if not pattern.search(text):
        raise ValueError(f"Marker block '{name}' not found in {DOC_PATH}")
    return pattern.sub(lambda m: f"{m.group(1)}\n{body}\n{m.group(3)}", text)


def main() -> None:
    threshold = Settings(_env_file=None).relevance_score_threshold
    data = load_records()
    text = DOC_PATH.read_text(encoding="utf-8")
    blocks = {
        "key-numbers": key_numbers(data["original"], data["heldout"], threshold),
        "original-table": score_table(data["original"], threshold),
        "heldout-table": score_table(data["heldout"], threshold),
        "alternatives-table": alternatives_table(data["original"], data["heldout"], threshold),
        "ocr-table": ocr_table(),
    }
    for name, body in blocks.items():
        text = replace_block(text, name, body)
    DOC_PATH.write_text(text, encoding="utf-8")
    print(f"Updated {len(blocks)} generated blocks in {DOC_PATH}")


if __name__ == "__main__":
    main()
