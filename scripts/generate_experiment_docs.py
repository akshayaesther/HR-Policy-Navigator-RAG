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
            leaks,
        ])
    lines = [
        "## 2. Prompt experiment", "",
        "Temperature 0 throughout. **Tuning set** = the 9 original in-scope questions the model wrongly refused plus the 5 original "
        "out-of-scope questions. **Held-out** = the 10 held-out questions (5 in-scope, 5 out-of-scope). Out-of-scope questions are sent "
        "to the model with the retrieval gate switched off, so this measures whether a looser prompt would answer things it should refuse. "
        "\"Correct\" for in-scope = every key fact present and no refusal sentence in the answer; for out-of-scope = the exact refusal sentence. "
        "Not every variant was run on every set (exploratory variants skipped the out-of-scope questions); `n/a` marks those. "
        "The baseline was run on the held-out set only; on the tuning set it is the saved full run, where all 9 were refused by definition. "
        "", "**Timings in this experiment are invalid and are not reported.** The `seconds` saved in `results/prompt_experiment.json` "
        "come from calls without a unique request id, so Ollama's prompt-prefix cache served repeated prefixes: the 3-chunk variants "
        "share their system prompt and first chunks with the 5-chunk variant run just before them, and several calls took 5 to 18 s "
        "for prompts of about 1,000 tokens, which is impossible at the measured prompt-processing speed of about 19 tokens/s "
        "(about 50 s). The correctness columns are unaffected. Use only the latency figures in section 3 "
        "(`results/latency_experiment.json`), which put a unique id at the start of every prompt.", "",
        *table(["Variant", "What changed", "Tune in-scope", "Tune out-of-scope", "Held-out in-scope", "Held-out out-of-scope", "Example-document leaks"], summary),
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
        for m in ps.get("models", []):
            lines += [f"`ollama ps` snapshot, `{m['name']}`: size {m['size'] / 1e9:.1f} GB, VRAM {m['size_vram'] / 1e9:.1f} GB, "
                      f"context {m['context_length']} tokens"
                      + (" (runs entirely on the CPU)." if m["size_vram"] == 0 else "."), ""]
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
                  "Three fixed questions (simple fact, table lookup, cross-document), averaged. Quality = mechanical key-fact check on those three answers. "
                  "**Exactly what was sent.** The run was started with `--prompt v2_clear_citation`. In `scripts/latency_experiment.py` that name selects "
                  "`PROMPT_VARIANTS[\"v2_clear_citation\"]` as the *system* text, used for every variant whose \"System prompt\" column says `v2_clear_citation`; "
                  "variants marked `compact` used the script's shorter `COMPACT_PROMPT` instead. The JSON records only this name, not the text. "
                  "That text is identical to the default `SYSTEM_PROMPT` (= `CLEAR_CITATION_PROMPT`): checked by string comparison. "
                  "The user prompt was built by `AnswerGenerator.build_prompt(question, chunks)` with its default `question_last=True` "
                  "(context first, question after, ending in `Answer:`; this default was already committed when the run was made), "
                  "so system text + layout = the **v6** configuration. The \"v6\" label itself is not stored in the JSON; it is inferred from the code. "
                  "Differences from `/ask`: the script prepends a unique `[request <id>]` line to every prompt (to defeat prompt caching), "
                  "retrieves with `engine.search(top_k=5)` only (no policy-graph expansion or as-of-date handling), and the 3B rows use the same texts on `qwen2.5:3b-instruct`. "
                  "Quality = mechanical key-fact check on only three answers: a very small sample.", "",
                  *table(["Variant", "Model", "Chunks", "Chunk text", "Options", "System prompt", "Avg TTFT s", "Avg total s", "Key facts present"], rows), "",
                  "Per call:", "",
                  *table(["Variant", "Question", "TTFT s", "Total s", "Prompt tok", "Output tok", "Correct", "Refused"],
                         [[v["variant"], q["question"][:55], q["ttft_s"], q["total_s"], q["prompt_tokens"], q["output_tokens"], q["correct"], q["refused"]]
                          for v in new["variants"] for q in v["questions"]]), ""]
    return lines


def grouping_section() -> List[str]:
    data = load("grouping_experiment.json")
    if not data:
        return []
    def frac(role: str) -> str:
        rows = [r for r in data if r["role"] == role]
        return f"{sum(r['correct'] for r in rows)}/{len(rows)}"
    cross = [r for r in data if r["role"] == "cross"]
    diagnosis = {r["question"]: r for r in (load("refusal_diagnosis.json") or [])}
    rows = []
    for r in cross:
        d = diagnosis.get(r["question"])
        chunks = "; ".join(f"{c['document'].replace('.pdf', '')} p{c['page']}" for c in d["chunks"]) if d else "-"
        facts = "all present" if d and all(d["facts_in_context"].values()) else "-"
        rows.append([r["question"], "pass" if r["correct"] else "FAIL", chunks, facts, r["answer"][:140].replace(chr(10), " ")])
    return [
        "## 5. Grouped-context experiment (cross-document) - not adopted", "",
        "Layout tried once: each document's chunks gathered under a short label (`=== Source N: file ===`), question last "
        "(`AnswerGenerator.build_prompt(..., group_by_document=True)`, setting `GROUP_CONTEXT_BY_DOCUMENT`, **off by default**). "
        "Retrieval gate off, v6 system prompt, temperature 0, one run per question (`results/grouping_experiment.json`).", "",
        *table(["Set", "Correct with grouped layout"], [
            ["2 cross-document questions failing with the flat layout", frac("cross")],
            ["16 in-scope originals not refused in the diagnosis (includes the scanned notice, which the gate refuses in `/ask`)", frac("in_scope_16")],
            ["10 out-of-scope (5 original + 5 held-out)", frac("out_of_scope")]]), "",
        "Decision rule (set beforehand): adopt only if both cross-document questions are fixed and nothing regresses. Only one was fixed, "
        "so grouping stays off and no further prompt rounds were run. One run per question at temperature 0 cannot separate a real gain "
        "from chance on a single question.", "",
        "### Known failures: the two cross-document questions", "",
        "Retrieval is not the cause: the chunks sent to the model include both documents, and the key facts are present in them (diagnosis, "
        "`results/refusal_diagnosis.json`). The failures come from the model.", "",
        *table(["Question", "Grouped layout", "Chunks sent (flat layout)", "Key facts in context", "Grouped-layout answer (start)"], rows), "",
    ]


def _answered_median(questions) -> str:
    """Median wall-clock seconds over in-scope questions that were answered (not refused)."""
    import statistics
    times = [q["latency_ms"] / 1000 for q in questions if q["type"] != "out-of-scope" and not q["refused"]]
    return f"{statistics.median(times):.1f} (n={len(times)})" if times else "-"


def fast_mode_section() -> List[str]:
    data = load("fast_mode_3b.json")
    if not data:
        return []
    saved = {"original 30": load("full.json"), "held-out 10": load("heldout_full.json")}
    rows = []
    for m in data["models"]:
        if "questions" in m:
            questions = m["questions"]
        else:  # default-model rows: read the saved full-evaluation JSON
            full = saved.get(m["label"].split(",")[0])
            questions = full["metrics"]["hybrid+rerank_full"]["questions"] if full else []
        rows.append([m["model"], m["label"], m["in_scope_correct"], m.get("in_scope_correct_before_refrigerator_fix", "-"),
                     m["out_of_scope_refused"], m["avg_latency_s"], m["avg_in_scope_latency_s"], _answered_median(questions)])
    return ["## 4. Optional fast mode (qwen2.5:3b-instruct) - NOT the default", "",
            data["note"], "",
            *table(["Model", "Setting", "In-scope answers correct (after refrigerator-facts correction)", "Same, before the correction", "Out-of-scope refused", "Avg s/question (all)", "Avg s/question (in-scope)", "Median s, answered"], rows), ""]


def main() -> None:
    parts = ["# Prompt tuning and latency", "",
             "Generated by `python -m scripts.generate_experiment_docs` from the saved JSON in `results/`. Do not edit by hand.", ""]
    for section in (diagnosis_section(), prompt_section(), latency_section(), fast_mode_section(), grouping_section()):
        parts += section
    DOC_PATH.write_text("\n".join(parts) + "\n", encoding="utf-8")
    print(f"Wrote {DOC_PATH}")


if __name__ == "__main__":
    main()
