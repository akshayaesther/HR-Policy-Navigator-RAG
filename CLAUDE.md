# CLAUDE.md

## Project

**Enterprise HR & Policy Navigator with Evaluated Hybrid Search** — a RAG system that answers employee
policy questions with document, page and version citations. When the retrieved context does not contain
the answer it refuses with exactly: `I cannot answer based on internal documentation.`

## Stack

- Windows, 16 GB RAM, **zero paid APIs** (everything runs locally).
- Backend: FastAPI, Pydantic v2, pydantic-settings (`backend/config.py` + `.env`).
- Ingestion: PyMuPDF + RapidOCR (scanned pages), cleaner, version/effective-date metadata.
- Embeddings: sentence-transformers `all-MiniLM-L6-v2`; persistent ChromaDB.
- Retrieval: BM25Plus (`rank_bm25`), hand-written RRF (k=60), cross-encoder reranker
  (`cross-encoder/ms-marco-MiniLM-L-6-v2`), cross-document policy graph.
- Generation: Ollama, model from `.env` (`qwen2.5:7b-instruct`), non-streaming HTTP.
- Frontend (planned): React + Vite + Tailwind in `frontend/`.

## Layout

`backend/{ingestion,embeddings,retrieval,generation,models,evaluation,mlops}`, `backend/main.py` (API),
`scripts/`, `tests/`, `docs/evaluation_results.md`, `results/*.json`, sample PDFs in `backend/data/documents`.

## Run

```powershell
.\.venv\Scripts\Activate.ps1
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000   # docs at /docs
pytest                                                            # full suite (~2 min)
python -m backend.evaluation.evaluate                             # evaluation (check --help for flags)
python -m scripts.make_sample_docs                                # regenerate sample PDFs
```

Ollama must be running locally for `/ask` generation (503 if unreachable, 502 on bad response).

## Rules

- Small, typed, documented modules; each gets a pytest test.
- Tests always use temporary storage (`tmp_path`, monkeypatched settings) — never the real vectorstore.
- Settings live in `config.py` and `.env` (mirror new ones in `.env.example`); no hard-coded tunables.
- Never invent features, metrics or results; report only what was actually run.
- Keep the exact refusal sentence; citations must include document, page and version.

## Status

- Done (Steps 1–8, first pass): setup and sample docs, messy-PDF ingestion with OCR, embeddings/Chroma/BM25,
  hybrid retrieval + rerank, Ollama generation and API, policy versioning with as-of-date retrieval,
  cross-document links (policy graph), first evaluation (30 questions, `docs/evaluation_results.md`).
- Last pytest run: 45 passed (~120 s).
- Known Step 8 issues: refusal accuracy 0.833 — the 0.1 reranker threshold wrongly refuses 5 in-scope
  questions; scanned-notice question is missed by dense/BM25/hybrid; full answer latency ~43 s average.
- Git: evaluation, policy graph, their tests, `docs/`, `results/` and several modified files are still
  **uncommitted**; `scanned_page3_300.png` in the root is a stray file.
- Remaining: fix Step 8 evaluation problems → Step 9 MLOps (`backend/mlops/` is empty) →
  Step 10 React frontend (`frontend/` is empty) → Step 11 README (currently stale).
