# CLAUDE.md

## Project

**Enterprise HR & Policy Navigator with Evaluated Hybrid Search** — a RAG system that answers employee
policy questions with document, page and version citations. When the retrieved context does not contain
the answer it refuses with exactly: `I cannot answer based on internal documentation.`

## Stack

- Windows, 16 GB RAM, CPU only (Intel UHD graphics, not used by Ollama), **zero paid APIs**.
- Backend: FastAPI, Pydantic v2, pydantic-settings (`backend/config.py` + `.env`).
- Ingestion: PyMuPDF + RapidOCR (scanned pages), cleaner, version/effective-date metadata.
- Embeddings: sentence-transformers `all-MiniLM-L6-v2`; persistent ChromaDB.
- Retrieval: BM25Plus (`rank_bm25`), hand-written RRF (k=60), cross-encoder reranker
  (`cross-encoder/ms-marco-MiniLM-L-6-v2`), cross-document policy graph.
- Generation: Ollama, model from `.env` (`qwen2.5:7b-instruct`, default; `qwen2.5:3b-instruct` is also installed), non-streaming HTTP.
- Frontend (planned): React + Vite + Tailwind in `frontend/`.

## Layout

- `backend/main.py` API; `backend/pipeline.py` is the **single question-answering pipeline** (`run_ask_pipeline`) used by
  both `/ask` and the evaluation (versions, as_of_date, graph expansion, relevance gate, generation, citations).
- `backend/retrieval/relevance_gate.py` the one refusal gate (`decide_refusal`); `backend/generation/prompts.py` prompt variants.
- `backend/evaluation/`: `evaluate.py`, `answer_checker.py`, `questions.json` (original 30), `heldout_questions.json` (10).
- `scripts/`: `collect_gate_signals`, `generate_threshold_tables`, `diagnose_refusals`, `prompt_experiment`,
  `latency_experiment`, `ocr_experiment`, `generate_experiment_docs`, `make_sample_docs`, `ingest_docs`.
- `docs/`: `evaluation_results.md`, `refusal_threshold.md`, `evaluation_question_changelog.md`, `prompt_and_latency.md` (not generated yet).
- `results/*.json` are experiment outputs; docs tables are generated from them (never typed by hand).

## Run

```powershell
.\.venv\Scripts\Activate.ps1
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000   # docs at /docs
pytest                                                            # full suite (~2 min)
python -m backend.evaluation.evaluate --full --heldout            # full evaluation (about an hour, needs Ollama)
python -m backend.evaluation.evaluate --render-only               # rebuild docs/evaluation_results.md from saved JSON
python -m scripts.generate_threshold_tables                       # refresh generated tables in docs/refusal_threshold.md
python -m scripts.generate_experiment_docs                        # build docs/prompt_and_latency.md from saved JSON
```

Ollama must be running locally for `/ask`. `/ask` returns 504 "still generating, try again" on a timeout,
503 "unavailable" when Ollama cannot be reached, 502 on a bad response. `OLLAMA_REQUEST_TIMEOUT` defaults to 300 s
because a 5-chunk answer takes about 90 to 100 s on this CPU (prompt processing about 19 tokens/s, generation about 4 tokens/s).

## Rules

- Small, typed, documented modules; each gets a pytest test.
- Tests always use temporary storage (`tmp_path`, monkeypatched settings) — never the real vectorstore.
- Settings live in `config.py` and `.env` (mirror new ones in `.env.example`); no hard-coded tunables.
- Never invent features, metrics or results; report only what was actually run.
- Keep the exact refusal sentence; citations must include document, page and version when the document has them.
- Tune on the original 30 questions only; validate on the held-out 10 and report both separately.
- Never edit an evaluation question without logging it in `docs/evaluation_question_changelog.md`.
- Do not commit unless asked. Do not run models or pytest while a timing experiment is running.

## Status (end of session, 2026-12-01 ~00:40; nothing committed)

**Wired in but NOT yet verified**
- **v6 is the default prompt** (`CLEAR_CITATION_PROMPT`: no examples, 5 chunks, question placed after the context;
  `AnswerGenerator.build_prompt(..., question_last=True)`). Its tests are **written but NOT yet run**
  (`tests/test_answer_generator.py`, `tests/test_answer_checker.py`, plus earlier refactor edits to `tests/test_relevance_gate.py`
  and `tests/test_evaluation.py`). Last pytest run was **83 passed**, before the prompt, checker and pipeline-test edits.
- **The full evaluation has NOT been rerun through the shared pipeline** with the v6 prompt and new checker. The current
  `results/full.json`, `results/heldout_*.json`, `results/retrieval_only.json` and `docs/evaluation_results.md` come from the
  earlier run (plain retrieval path, old prompt, old checker) and will be overwritten by the next run; do not quote them as current.
- **The latency experiment was interrupted and must be rerun from the start.** It saved one variant only, renamed
  `results/latency_experiment_partial_INTERRUPTED.json` (do not use). `results/latency_experiment_nonstreaming.json` is a
  complete earlier run (old prompt layout) and is valid for what it measured.

**Done and measured (from saved JSON / docs)**
- Refusal gate: raw reranker logit threshold **-5.65** (`docs/refusal_threshold.md`); graph-expanded chunks (fixed 0.5 score) are ignored by the gate.
  Retrieval-gate refusal accuracy 0.8333 -> 0.9667 on the original 30 (only the scanned notice is wrongly refused, deliberately), 1.0 on the held-out 10.
  The held-out set is much easier than the original (gap about 10.8 vs 2.96 logits), so that 10/10 is weak evidence.
- Diagnosis: all 10 in-scope questions the model refused (9 original, 1 held-out) have the answer in the context: a prompt problem, not retrieval (`results/refusal_diagnosis.json`).
- Prompt experiment (`results/prompt_experiment.json`): on the 9 refused original questions the old prompt answered 0; v6 answers 6; v4 (with fictional examples) 7 but once cited the fake `Sample_Travel.pdf`;
  v6 also answers 5/5 held-out in-scope and refuses 10/10 out-of-scope with the gate off. The 3-chunk no-examples variant (v7) answered only 3/9.
- Timeout default raised 60 -> 300 s. The first full run was invalid (timeouts reported as "Ollama unavailable") and its figures were removed.
- Answer checker rewritten (case, hyphens, punctuation, currency, thousands separators; fails mixed refusal+answer). HDHP reference answer corrected 9000 -> 12000 (PDF confirms; logged in `docs/evaluation_question_changelog.md`).
- Ollama runs the 7B model **100% on CPU** (4096 context). qwen2.5:3b-instruct (1.9 GB) is installed; with the old prompt it refused 2 of 3 test questions.

**Known failures**
- Still failing with v6 on the tuning set: the **2 cross-document questions** ("Do work-from-home days reduce annual leave balance?",
  "Which policy governs pre-approved leave during scheduled remote days?") and the **refrigerator question** (the answer says the items are
  disposed of but not "every Friday", so the key-fact check fails; needs checking by eye).
- Scanned notice is wrongly refused: RapidOCR loses most word spaces; resolution, contrast and character-box respacing did not help (`results/ocr_experiment.json`). No English recognizer was downloaded.

## Next steps, in order

1. Run `pytest` (nothing else running) and fix any failures from the prompt, checker and pipeline-test edits.
2. Rerun the latency experiment from the start: `python -m scripts.latency_experiment --prompt v2_clear_citation` (streaming TTFT; shorter prompts; 3b retest). Snapshot `ollama ps` to `results/ollama_ps.json` while the model is loaded.
3. Check the refrigerator question by eye (is "disposed of" an acceptable answer to the question as asked?).
4. Try the small cross-document fix (the 2 failing cross-document questions); tune on the original 30 only, validate on the held-out 10.
5. Add the citation validator with tests (reject cited documents that are not in the context, e.g. the `Sample_Travel.pdf` leak).
6. Run the full evaluation: `python -m backend.evaluation.evaluate --full --heldout`; list failed questions with reasons.
7. Regenerate the docs from saved JSON only (`--render-only`, `generate_threshold_tables`, `generate_experiment_docs`) and update this status.
8. Step 9 MLOps (`backend/mlops/` is empty) -> Step 10 React frontend (`frontend/` is empty) -> Step 11 README (stale).
