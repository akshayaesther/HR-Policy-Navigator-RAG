# MLOps

Lean MLOps layer added on branch `mlops`. It changes no retrieval, prompt or evaluation behaviour and writes nothing into `results/`.

| Piece | Files | Run / use |
|---|---|---|
| Docker (backend only) | `Dockerfile`, `docker-compose.yml`, `.dockerignore` | `docker compose up --build` |
| CI | `.github/workflows/ci.yml`, `scripts/ci_retrieval_check.py`, `backend/mlops/quality_gate.py` | runs on every push / PR |
| Request log + metrics | `backend/mlops/request_log.py`, `backend/main.py` | `logs/ask_requests.jsonl`, `GET /metrics` |
| Index fingerprint | `backend/mlops/index_manager.py` | automatic at startup |
| Experiment tracking | `backend/mlops/tracking.py`, `backend/evaluation/evaluate.py` | `mlflow ui` |

## 1. Docker (UNTESTED)

Docker is **not installed** on the machine where these files were written, so `Dockerfile` and `docker-compose.yml` have **never been built or run**. Treat them as a first draft and expect to fix small things on the first `docker compose up --build`.

- Image: `python:3.10-slim`, installs `requirements.txt`, copies `backend/` and `scripts/`, downloads the embedding and reranker models at build time, serves `uvicorn backend.main:app` on port 8000, has a `/health` health check.
- `docker-compose.yml` runs the backend only (the React frontend does not exist yet). It reads `.env` (copy `.env.example` first, so `OLLAMA_MODEL` comes from there) and overrides `OLLAMA_BASE_URL=http://host.docker.internal:11434` so the container reaches Ollama running on the host. `extra_hosts: host.docker.internal:host-gateway` makes that name work on Linux too.
- Volumes keep the index (`backend/data/vectorstore`), the documents and `logs/` outside the container.
- Ollama is not part of the compose file; start it on the host as before.
- First start: the index is empty, so the startup check (section 4) builds it from the documents folder (the scanned PDF goes through OCR, so it takes a while).

## 2. CI (`.github/workflows/ci.yml`)

On every push and pull request, on `ubuntu-latest` with **Python 3.10** (the virtual environment here is 3.10.0):

1. install `requirements.txt` (pip cache enabled through `actions/setup-python`);
2. restore the Hugging Face model cache (`HF_HOME=.cache/huggingface`, `actions/cache`);
3. `pytest`: the tests stub generation, so Ollama is not needed;
4. `python -m scripts.ci_retrieval_check`: builds a temporary index from the sample documents and runs the original 30 questions through retrieval only (no LLM). It **fails the build** when `hybrid+rerank` Hit@5 or MRR is below the minimums in config.

Thresholds live in `backend/config.py` / `.env`: `CI_MIN_HIT_AT_5=0.92`, `CI_MIN_MRR=0.85`. The recorded baseline (`results/retrieval_only.json`) is Hit@5 1.00 and MRR 0.9333; the margin allows for small embedding differences between Windows and Linux. `tests/test_mlops.py` checks that the defaults stay at or below that baseline. The workflow has run on GitHub and passed (2/2 checks on PR #2); the Linux Hit@5 and MRR values were not recorded. The retrieval check was also run locally (see the status note at the end).

## 3. Request log and `GET /metrics`

Every `/ask` call appends one JSON line to `logs/ask_requests.jsonl` (`ASK_LOG_PATH`; the `logs/` folder is gitignored):

```json
{"timestamp": "...", "query": "...", "mode": "hybrid_rerank", "top_k": null, "as_of_date": null,
 "model": "qwen2.5:7b-instruct", "latency_ms": 91234.5, "error": null,
 "retrieved": [{"document": "Leave_Policy_v2.pdf", "page": 2, "score": 3.1, "version": "2.0"}],
 "best_score": 3.1, "refused": false, "refused_by": null, "mixed_refusal": false,
 "generated": true, "unverified_citations": 0}
```

`refused_by` is `gate` (no model call) or `model`. A failed call (Ollama down or slow) is logged with `error` set to the exception name and `refused: null`. The log stores the employee's question text, so treat the file as sensitive. Log-writing errors are swallowed and never fail a request.

`GET /metrics` returns counts since the server started: `request_count`, `error_count`, `refused_count`, `median_latency_ms` and `refusal_rate`. Median and refusal rate cover only calls that completed (errors excluded). The counters are in memory, so they reset when the server restarts; the log file keeps the full history. Median uses the most recent 10,000 calls.

## 4. Index fingerprint and automatic rebuild

The vector-store folder now contains `index_config.json` with the settings that decide what is inside the index: `embedding_model_name`, `chunk_size`, `chunk_overlap`, `chroma_collection_name` (plus build time and chunk count for information). At startup (`AUTO_REBUILD_INDEX=true`) the app compares it with the current settings:

| Situation | Action |
|---|---|
| fingerprint equals current settings | nothing |
| fingerprint differs | rebuild both indexes and the policy graph from the documents folder, write the new fingerprint |
| no fingerprint, empty index | build from the documents folder |
| no fingerprint, index already has data (made before this feature) | **adopt** the current settings without rebuilding, because the old settings cannot be known |

Limits: the reranker model and the relevance threshold are not part of the index, so changing them needs no rebuild. A rebuild takes as long as embedding every chunk (OCR included). The rebuild re-reads the documents folder, using `.policy_registry.json` for versions where it exists; it does not restore documents that were deleted from the folder. If the startup check fails, the error is logged and the API still starts.

## 5. MLflow (local)

`python -m backend.evaluation.evaluate ...` now also logs one MLflow run (`backend/mlops/tracking.py`) into `mlruns/` (gitignored, local file store, no server): `MLFLOW_DIR`, `MLFLOW_EXPERIMENT`, switch off with `MLFLOW_ENABLED=false`. Only the `mlflow-skinny` package is required.

- **Parameters:** `prompt_version` (`v6_clear_citation_question_last`), `question_last`, `group_context_by_document`, `top_k` (5), `bm25_top_k`, `vector_top_k`, `model` (`none (retrieval-only)` when `--full` is not used), `temperature`, `relevance_score_threshold`, embedding and reranker model names, `chunk_size`, `chunk_overlap`, dataset, question count.
- **Metrics:** per retrieval mode `hit_at_5`, `mrr`, `citation_accuracy`, `refusal_accuracy`, `average_latency_ms` (names like `hybrid_rerank.hit_at_5`); with `--full`, `full.answer_correctness`, `full.refusal_accuracy`, `full.generation_errors` and so on, and `heldout_full.*` with `--heldout`.
- `python -m scripts.ci_retrieval_check --track` logs the retrieval-only run too.
- Browse runs: `mlflow ui --backend-store-uri mlruns` (needs the full `mlflow` package; `mlflow-skinny` has no UI).

The prompt version label is a constant in `backend/mlops/tracking.py`; update it when the prompt changes.

## Tests

`tests/test_mlops.py` (fake embedder, stubbed retrieval and generation, temporary folders): fingerprint match / change / adopt / first build, rebuild on a changed embedding model, chunk size or overlap, one log line per `/ask` call (answered, mixed refusal, gate refusal, Ollama error), `/metrics` values, log failures not breaking requests, MLflow params and metrics, CI threshold pass / fail. `tests/conftest.py` points the request log at a temporary file and turns off the startup rebuild during tests.

## What was actually verified (2026-12-01)

- `pytest`: 127 passed (111 earlier tests + 16 in `tests/test_mlops.py`).
- `python -m scripts.ci_retrieval_check --track` run locally on Windows: hybrid+rerank Hit@5 1.0, MRR 0.9333 (same as `results/retrieval_only.json`), gate PASS, one MLflow run written to `mlruns/`. No file in `results/` or `docs/evaluation_results.md` was touched.
- The GitHub Actions workflow ran on PR #2 and passed (2/2 checks, as reported by the user).
- **Not verified:** the Docker files (Docker not installed), the startup rebuild against the real vector store (covered by tests with temporary storage only), and the live `/ask` log and `/metrics` with Ollama (covered by tests with stubbed generation).
