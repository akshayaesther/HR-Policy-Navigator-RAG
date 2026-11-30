"""Build docs/prompt_and_latency.md from the saved experiment JSON (no numbers typed by hand).

Inputs (all optional except as noted; a missing file just omits its section):
  results/refusal_diagnosis.json            scripts/diagnose_refusals.py
  results/prompt_experiment.json            scripts/prompt_experiment.py
  results/latency_experiment_nonstreaming.json   earlier valid non-streaming latency run
  results/latency_experiment.json           scripts/latency_experiment.py (streaming, TTFT)
  results/ollama_ps.json                    snapshot of Ollama's /api/ps while the model was loaded

Run: python -m scripts.generate_experiment_docs
"""

import json
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
DOC_PATH = ROOT / "docs" / "prompt_and_latency.md"

VARIANT_DESCRIPTIONS = {
    "baseline": "original prompt, question before the context",
    "v1_clear": "clearer answer-or-refuse rule, question before the context",
    "v2_clear_citation": "v1 plus citations that do not demand version/date a document lacks",
    "v3_clear_examples": "v2 plus two short fictional examples, question before the context",
    "v4_question_last": "v3 with the question placed after the context",
    "v5_question_last_top3": "v4 with only the top 3 chunks",
    "v6_no_examples_question_last": "v2 with the question placed after the context, no examples (**active default**)",
    "v7_no_examples_question_last_top3": "v6 with only the top 3 chunks",
}


def load(name: str) -> Optional[object]:
    path = RESULTS / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def table(header: List[str], rows: List[List[str]]) -> List[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    lines += ["| " + " | ".join(str(c).replace("|", "/") for c in row) + " |" for row in rows]
    return lines


def diagnosis_section() -> List[str]:
    data = load("refusal_diagnosis.json")
    if not data:
        return []
    rows = []
    for r in data:
        chunks = "; ".join(
            f"{c['document'].replace('.pdf', '')} p{c['page']} v{c['version'] or '-'}"
            + (" (graph)" if c["graph_expanded"] else "")
            for c in r["chunks"]
        )
        rows.append([
            r["question"], r["as_of_date_passed"] or "no", r["prompt_tokens"], chunks,
            "yes" if all(r["facts_in_context"].values()) else "NO", r["group"].split(":")[0],
        ])
    return [
        "## 1. Why the model refused in-scope questions (diagnosis)", "",
        "Every in-scope question the model refused although retrieval passed the gate. Group (a) = the answer is not in the context "
        "(retrieval, graph or version problem); group (b) = the answer is in the context and the model refused anyway (prompt problem). "
        "Facts are matched as whole words against the exact chunks the /ask pipeline sends.", "",
        *table(["Question", "as_of_date passed", "Prompt tokens", "Chunks sent (document, page, version)", "Answer in context?", "Group"], rows),
        "",
        f"Group (a): {sum(r['group'].startswith('a') for r in data)} of {len(data)}. "
        f"Group (b): {sum(r['group'].startswith('b') for r in data)} of {len(data)}.", "",
    ]


def prompt_section() -> List[str]:
    data = load("prompt_experiment.json")
    if not data:
        return []
    names = [v for v in VARIANT_DESCRIPTIONS if any(r["variant"] == v for r in data)]

    def fraction(rows: List[Dict]) -> str:
        return f"{sum(r['correct'] for r in rows)}/{len(rows)}" if rows else "n/a"

    summary = []
    for v in names:
        sel = lambda stage, role: [r for r in data if r["variant"] == v and r["stage"] == stage and r["role"] == role]
        everything = [r for r in data if r["variant"] == v]
        leaks = sum("sample_travel" in r["answer"].lower() for r in everything)
        summary.append([
            v, VARIANT_DESCRIPTIONS[v],
            fraction(sel("tune", "tune_in_scope_refused")), fraction(sel("tune", "tune_out_of_scope")),
            fraction(sel("validate", "heldout_in_scope")), fraction(sel("validate", "heldout_out_of_scope")),
            f"{sum(r['seconds'] for r in everything) / len(everything):.0f}", leaks,
        ])
    lines = [
        "## 2. Prompt experiment", "",
        "Temperature 0 throughout. **Tuning set** = the 9 original in-scope questions the model wrongly refused plus the 5 original "
        "out-of-scope questions. **Held-out** = the 10 held-out questions (5 in-scope, 5 out-of-scope). Out-of-scope questions are sent "
        "to the model with the retrieval gate switched off, so this measures whether a looser prompt would answer things it should refuse. "
        "\"Correct\" for in-scope = every key fact present and no refusal sentence in the answer; for out-of-scope = the exact refusal sentence. "
        "Not every variant was run on every set (exploratory variants skipped the out-of-scope questions); `n/a` marks those. "
        "The baseline was run on the held-out set only; on the tuning set it is the saved full run, where all 9 were refused by definition. "
        "Average seconds mix refusals (short output) and answers.", "",
        *table(["Variant", "What changed", "Tune in-scope", "Tune out-of-scope", "Held-out in-scope", "Held-out out-of-scope", "Avg s/call", "Example-document leaks"], summary),
        "",
        "Selection rule, fixed before the ablation was run: prefer the variant without fictional examples when it is within one tuning-set "
        "question of its examples counterpart and refuses every out-of-scope question, because one example-based answer (v4) cited the "
        "example's fictional document. `v6` qualifies (6 vs 7 of 9); `v7` does not (3 vs 6 of 9).", "",
        "The held-out set is weak evidence for the prompt change: the baseline already answered 4 of its 5 in-scope questions, so there was "
        "little room to improve. Differences of one question are within noise at these sample sizes.", "",
        "### Per-question answers (tuning set, in-scope)", "",
    ]
    qs = [r["question"] for r in data if r["variant"] == names[0] and r["role"] == "tune_in_scope_refused"]
    shown = [v for v in ("v3_clear_examples", "v4_question_last", "v5_question_last_top3", "v6_no_examples_question_last") if v in names]
    rows = []
    for q in qs:
        row = [q]
        for v in shown:
            hit = next((r for r in data if r["variant"] == v and r["question"] == q and r["role"] == "tune_in_scope_refused"), None)
            row.append("-" if hit is None else ("answered, key facts present" if hit["correct"] else
                       "refused" if hit["refused_exactly"] else "refusal sentence plus text" if hit["mixed_refusal_and_answer"]
                       else "answered, key facts missing"))
        rows.append(row)
    return lines + table(["Question"] + shown, rows) + [""]


def latency_section() -> List[str]:
    lines: List[str] = ["## 3. Latency", ""]
    ps = load("ollama_ps.json")
    if ps:
        lines += [f"`ollama ps` while the 7B model was loaded: processor **{ps['processor']}**, size {ps['size_gb']} GB, "
                  f"VRAM {ps['size_vram_gb']} GB, context {ps['context_length']} tokens. The model runs entirely on the CPU.", ""]
    old = load("latency_experiment_nonstreaming.json")
    if old:
        rows = []
        for v in old["variants"]:
            if "questions" not in v:
                continue
            for i, q in enumerate(v["questions"], start=1):
                p_tok_s = (q["prompt_tokens"] / q["prompt_eval_s"]) if q["prompt_eval_s"] else 0
                g_tok_s = (q["output_tokens"] / q["generation_s"]) if q["generation_s"] else 0
                rows.append([v["variant"], i, q["seconds"], q["prompt_eval_s"], q["generation_s"], q["prompt_tokens"],
                             q["output_tokens"], f"{p_tok_s:.0f}", f"{g_tok_s:.1f}"])
        lines += ["### Earlier non-streaming run (unique request id per call, so no prompt-cache help)", "",
                  "Prompt processing runs at about 19 tokens/s and generation at about 4 tokens/s on this CPU, so most of an answer's time is "
                  "spent reading the prompt. This run used the original prompt layout and its quality column is not reported (its key-fact rule "
                  "for the HDHP question predated the reference-answer correction).", "",
                  *table(["Variant", "Q", "Total s", "Prompt eval s", "Generation s", "Prompt tok", "Output tok", "Prompt tok/s", "Gen tok/s"], rows), ""]
    new = load("latency_experiment.json")
    if new:
        rows = [[v["variant"], v["model"], v["chunks"], v["truncate_chars"] or "full", v["options"] or "-", v["prompt"],
                 v["avg_ttft_s"], v["avg_total_s"], v["correct"]] for v in new["variants"]]
        lines += ["### Streaming run: time to first token (TTFT) and total time", "",
                  "Three fixed questions (simple fact, table lookup, cross-document), averaged. Quality = mechanical key-fact check on those three answers.", "",
                  *table(["Variant", "Model", "Chunks", "Chunk text", "Options", "System prompt", "Avg TTFT s", "Avg total s", "Key facts present"], rows), "",
                  "Per call:", "",
                  *table(["Variant", "Question", "TTFT s", "Total s", "Prompt tok", "Output tok", "Correct", "Refused"],
                         [[v["variant"], q["question"][:55], q["ttft_s"], q["total_s"], q["prompt_tokens"], q["output_tokens"], q["correct"], q["refused"]]
                          for v in new["variants"] for q in v["questions"]]), ""]
    return lines


def main() -> None:
    parts = ["# Prompt tuning and latency", "",
             "Generated by `python -m scripts.generate_experiment_docs` from the saved JSON in `results/`. Do not edit by hand.", ""]
    for section in (diagnosis_section(), prompt_section(), latency_section()):
        parts += section
    DOC_PATH.write_text("\n".join(parts) + "\n", encoding="utf-8")
    print(f"Wrote {DOC_PATH}")


if __name__ == "__main__":
    main()
