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
- Frontend: React + Vite + Tailwind + Recharts in `frontend/` (Node 26 / npm 11 here); how to run and test it: `frontend/README.md`.

## Layout

- `backend/main.py` API; `backend/pipeline.py` is the **single question-answering pipeline** (`run_ask_pipeline`) used by
  both `/ask` and the evaluation (versions, as_of_date, graph expansion, relevance gate, generation, citations).
- `backend/mlops/`: `index_manager.py` (fingerprint + rebuild), `request_log.py` (JSONL log, `/metrics`), `tracking.py` (MLflow), `quality_gate.py` (CI thresholds); `docs/mlops.md`.
- `backend/retrieval/relevance_gate.py` the one refusal gate (`decide_refusal`); `backend/generation/prompts.py` prompt variants.
- `backend/evaluation/`: `evaluate.py`, `answer_checker.py`, `questions.json` (original 30), `heldout_questions.json` (10).
- `scripts/`: `collect_gate_signals`, `generate_threshold_tables`, `diagnose_refusals`, `prompt_experiment`,
  `latency_experiment`, `ocr_experiment`, `generate_experiment_docs`, `make_sample_docs`, `ingest_docs`.
- `docs/`: `evaluation_results.md`, `refusal_threshold.md`, `evaluation_question_changelog.md`, `prompt_and_latency.md` (not generated yet).
- `frontend/src/`: `pages/` (Assistant, Documents, Quality, Status), `components/`, `services/api.js` (all API calls; base URL from `VITE_API_URL`), tests next to the code (vitest).
- `backend/evaluation/results_summary.py` read-only summary of `results/*.json` behind `GET /quality`.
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

Frontend (second terminal; first time `copy .env.example .env` and `npm install` in `frontend/`):

```powershell
cd frontend; npm run dev       # http://127.0.0.1:5173 (port fixed: the backend CORS allows only 5173)
npm test                       # frontend tests (vitest)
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

## Status (2026-12-09; evaluated; Step 9 merged to main in PR #2; Step 10 built on branch `frontend`, uncommitted; on 2026-12-10, with the verifiability changes uncommitted on main: pytest 214 passed + 3 expected failures, vitest 47 passed)

All items from the previous "next steps" 1-7 are done. Every figure below comes from saved JSON in `results/` and the generated docs.

**Wired in and verified**
- **v6 is the default prompt** (`CLEAR_CITATION_PROMPT`, 5 chunks, question last). **Grouped context is implemented but OFF**
  (`GROUP_CONTEXT_BY_DOCUMENT=false`): it fixed only 1 of the 2 failing cross-document questions, so it was not adopted and no more prompt rounds were run.
- **Single refusal rule** (`prompts.is_refusal`): any reply containing the refusal sentence is refused (`refused=true`, exact sentence returned, retrieved sources listed).
  2 of the original 30 are such mixed replies; `raw_model_reply` keeps the text in the evaluation JSON.
- **Citation validator** (`backend/generation/citation_validator.py`): file name, title, PDF heading and document code map to one canonical document; cited documents and pages must be in the chunks sent.
  Problems are returned as `unverified_citations`. The **"Policy version(s) used" footer** lists only cited, validator-passed documents.
- Refrigerator question: expected facts changed "friday + dispose" -> "dispose" (changelog row 23); checker unchanged.

**Final evaluation (shared pipeline, 7B default, v6, new checker; `docs/evaluation_results.md`)**
- Original 30: refusal accuracy 0.900 (before, old prompt/300 s run in `results/previous_run/`: 0.667); in-scope answers 22/25 = 0.88 (21/25 = 0.84 before the refrigerator correction).
  Held-out 10: refusal accuracy 1.0, in-scope 5/5 (before: 0.90 and 0.60).
- The 0.88 is NOT unbiased: the prompt was tuned on the 9 originals the model had refused (7/9 correct now) and the 5 out-of-scope originals (5/5 refused); the other 16 in-scope originals score 15/16.
  The held-out set is easy (gap about 10.8 vs 2.96 logits), so 10/10 is weak evidence.
- Refusal gate: raw reranker logit threshold **-5.65** (`docs/refusal_threshold.md`); graph-expanded chunks are ignored by the gate.
- Latency, 7B non-streaming on CPU (median / slowest of answered; median of refused): original 30 answered 92.9 / 124.8 s (n=22), refused 1.1 s (gate refusals about 1 s, the 2 model refusals median 55 s);
  held-out 10 answered 98.6 / 119.6 s (n=5), refused 0.9 s. `results/latency_experiment.json` used `--prompt v2_clear_citation` (same text as v6, question order differs; the docs say so). The old `prompt_experiment.json` timings are invalid (prompt cache) and must not be used.
- Ollama runs the 7B model 100% on CPU (4096 context).

**Step 9 MLOps (commit 7e1257a, merged in PR #2; details in `docs/mlops.md`)**
- Built: `Dockerfile` + `docker-compose.yml` (backend only, Ollama stays on the host); GitHub Actions `.github/workflows/ci.yml` (pytest, then `scripts/ci_retrieval_check.py`, a retrieval-only gate on the sample docs that fails below `CI_MIN_HIT_AT_5=0.92` / `CI_MIN_MRR=0.85`);
  per-request JSONL log (`logs/ask_requests.jsonl`, gitignored, contains question text) and `GET /metrics` (in-memory counts, median latency, refusal rate);
  index fingerprint (`index_config.json` in the vectorstore) with automatic rebuild at startup when embedding model, chunk size/overlap or collection name changed (`AUTO_REBUILD_INDEX`);
  local MLflow tracking of evaluation runs (`mlruns/`, gitignored, `MLFLOW_ENABLED`). Code in `backend/mlops/`; no retrieval, prompt or evaluation behaviour changed.
- Verified: `pytest` 127 passed (16 new in `tests/test_mlops.py`, temporary storage, stubbed generation); `python -m scripts.ci_retrieval_check --track` run locally on Windows: hybrid+rerank Hit@5 1.0, MRR 0.9333 (matches `results/retrieval_only.json`), gate PASS, one MLflow run written; `results/` and `docs/evaluation_results.md` untouched.
  The GitHub Actions run for PR #2 passed (2/2 checks green, as reported by the user; the Linux Hit@5/MRR values were not recorded here).
- **Untested:** the Docker image build and `docker compose up` (Docker not installed on this machine); the startup rebuild/adoption on the real vector store (tests use temporary storage only; an old index without a fingerprint is adopted, not rebuilt); live `/ask` logging and `/metrics` against a running Ollama (tests stub generation).

**Step 10 React frontend (branch `frontend`, uncommitted; `frontend/README.md` has start and click-through instructions)**
- Built: Assistant (question, mode, as-of date, Fast/Accurate, elapsed-time wait with Cancel, citation chips, version footer, calm refusal card, mixed refusals labelled "Related sources retrieved", sources in labelled groups "Cited in the answer" / "Also retrieved" (one neutral group when nothing valid was cited), each chip a button that opens its chunk text in a panel below the chips (no hover tooltip); retrieved chunks with scores, linked policies, latency);
  Documents (drag-and-drop upload, table with family/version/status/effective date/pages, delete with confirmation, View changes); Quality (Recharts bars of Hit@5/MRR per mode and refusal/answer results for original 30 and held-out 10, exact numbers in tables, small-test-set note); Status (`/health` + `/metrics`); an offline message with the start commands.
- Backend additions (no scoring or evaluation logic changed): CORS limited to the Vite dev origins (`CORS_ALLOW_ORIGINS`); `pages` in `GET /documents`; `mixed_refusal`, `model` and `cited_documents` (validator-passed cited files, the same set as the version footer) in the `/ask` response;
  `/ask` option `model_choice` = `accurate` | `fast` mapped to `OLLAMA_ACCURATE_MODEL` / `OLLAMA_FAST_MODEL` (anything else gives 422; omitted = unchanged default `OLLAMA_MODEL`); read-only `GET /quality` (`RESULTS_DIR`).
  Bug fixed on the way: `vector_store.update_document_metadata` lacked its `get_bm25_index` import, so `GET /documents` returned 500 on a documents folder without `.policy_registry.json` (regression test added). That first call also created `backend/data/documents/.policy_registry.json` (now gitignored; a fresh clone recreates it from the documents folder, covered by `test_registry_is_recreated_from_the_documents_folder`).
- Verified: full backend suite 145 passed (127 + 18 new: cited_documents, registry recreation, CORS, pages, bm25 import, `mixed_refusal`, model choice, `/quality`); frontend 36 vitest tests; `vite build` succeeds; in the real browser against the real backend: Documents table and View changes, Assistant gate refusal (about 1 s, 5 chunks), Quality charts (bars match the saved JSON), Status empty state.
- **Untested:** a full in-scope answer through the UI on 7B and on 3B (1 to 2 minutes), the mixed-refusal card and Linked policies panel against real model output (covered by component tests with mock data), upload and delete on the real documents folder in the browser (backend tests only), Cancel against a real long request (the server keeps generating), phone-width layout and a screen-reader pass, the Docker compose setup with the frontend (compose still runs the backend only).
- The Fast/Accurate hints ("1 to 2 minutes", "under a minute") come from the recorded medians (7B 92.9 s, 3B 37.7 s); the Quality page shows saved numbers only and never computes new ones.

**Optional fast mode, NOT the default** (`OLLAMA_MODEL=qwen2.5:3b-instruct`; `results/fast_mode_3b.json`, `docs/prompt_and_latency.md` section 4)
- Original 30: in-scope 21/25 (20/25 before the refrigerator correction), out-of-scope refused 5/5, avg 29.7 s/question, median answered 37.7 s.
  Held-out 10: 5/5 and 5/5, avg 20.5 s, median answered 40.9 s. It fails the same 3 questions as 7B plus the June 1, 2024 leave-days version question. One-question differences are within noise.

**Known failures (original 30; none on held-out)**
- Two cross-document questions ("Do work-from-home days reduce annual leave balance?", "Which policy governs pre-approved leave during scheduled remote days?"): the model replies with the refusal sentence plus explanation although retrieval had both documents and the facts (`docs/prompt_and_latency.md` section 5).
- Scanned notice is refused by the gate: RapidOCR loses most word spaces; resolution, contrast and respacing did not help (`results/ocr_experiment.json`).

## Next steps, in order

1. Test the frontend with Ollama running (the untested items above), then fix what you find.
2. Step 11 README (stale; should cover the frontend, Docker, CI and the evaluation figures).
3. Optional: run the untested Step 9 items (Docker build, startup rebuild on a copy of the real index); rerun the 7B and 3B latency rows with the exact v6 prompt order (`--prompt` currently `v2_clear_citation`).
