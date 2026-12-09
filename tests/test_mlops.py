"""MLOps pieces: index fingerprint + auto-rebuild, /ask JSON log, /metrics, MLflow logging, CI gate.

Everything uses temporary storage, a fake embedder and stubbed retrieval/generation: no models, no Ollama.
"""

import json
from pathlib import Path
from typing import List

import pytest
from fastapi.testclient import TestClient

import backend.main as main_module
from backend.config import Settings
from backend.embeddings.vector_store import ChromaVectorStore
from backend.mlops import index_manager
from backend.mlops.quality_gate import check_thresholds
from backend.mlops.request_log import MetricsTracker, RequestLogger
from backend.mlops.tracking import evaluation_metrics, evaluation_params, log_evaluation_run
from backend.models.search import SearchResult
from backend.retrieval.bm25_index import BM25Index
from backend.retrieval.policy_graph import PolicyGraph


# ---------------------------------------------------------------- index fingerprint


class FakeEmbedder:
    """Deterministic 8-number vectors so no model is downloaded."""

    @staticmethod
    def _vector(text: str) -> List[float]:
        return [float((hash(text) >> shift) % 7) + 1.0 for shift in range(8)]

    def embed_text(self, text: str) -> List[float]:
        return self._vector(text)

    def embed_chunks(self, chunks, batch_size: int = 32) -> List[List[float]]:
        return [self._vector(chunk.content) for chunk in chunks]


def _setup(tmp_path: Path, **overrides):
    documents = tmp_path / "documents"
    documents.mkdir()
    (documents / "Leave_Policy_v1.md").write_text("# Leave\nVersion: 1.0\nEmployees receive 20 days of annual leave.\n", encoding="utf-8")
    (documents / "Leave_Policy_v2.md").write_text("# Leave\nVersion: 2.0\nEmployees receive 24 days of annual leave.\n", encoding="utf-8")
    settings = Settings(base_dir=tmp_path, documents_dir=Path("documents"), vectorstore_dir=Path("vectorstore"), **overrides)
    store_dir = settings.get_resolved_vectorstore_dir()
    store = ChromaVectorStore(persist_dir=store_dir, collection_name="test_collection", embedder=FakeEmbedder())
    bm25 = BM25Index(index_path=store_dir / "bm25.pkl")
    graph = PolicyGraph(store_dir / "graph.json")
    return settings, store, bm25, graph


def test_first_run_builds_index_and_writes_fingerprint(tmp_path) -> None:
    settings, store, bm25, graph = _setup(tmp_path)
    assert index_manager.ensure_index_current(settings, store, bm25, graph) == "built"
    assert store.count() > 0 and store.count() == len(bm25.chunks)
    stored = index_manager.read_fingerprint(settings.get_resolved_vectorstore_dir())
    assert stored == index_manager.current_fingerprint(settings)
    assert stored["embedding_model_name"] == settings.embedding_model_name
    # latest version active, older one superseded
    assert {c.status for c in bm25.chunks if c.version == "2.0"} == {"active"}
    assert {c.status for c in bm25.chunks if c.version == "1.0"} == {"superseded"}


def test_unchanged_config_does_not_rebuild(tmp_path, monkeypatch) -> None:
    settings, store, bm25, graph = _setup(tmp_path)
    index_manager.ensure_index_current(settings, store, bm25, graph)
    monkeypatch.setattr(index_manager, "rebuild_index", lambda *a, **k: pytest.fail("must not rebuild"))
    assert index_manager.ensure_index_current(settings, store, bm25, graph) == "unchanged"


@pytest.mark.parametrize(
    "override",
    [{"embedding_model_name": "other/model"}, {"chunk_size": 200}, {"chunk_overlap": 10}],
)
def test_changed_config_triggers_rebuild(tmp_path, override) -> None:
    settings, store, bm25, graph = _setup(tmp_path)
    index_manager.ensure_index_current(settings, store, bm25, graph)
    store.add_chunks([])  # no-op; the stale index is whatever the first build produced
    changed = settings.model_copy(update=override)
    assert index_manager.ensure_index_current(changed, store, bm25, graph) == "rebuilt"
    assert index_manager.read_fingerprint(settings.get_resolved_vectorstore_dir()) == index_manager.current_fingerprint(changed)
    assert store.count() == len(bm25.chunks) > 0  # rebuilt, not duplicated


def test_existing_index_without_fingerprint_is_adopted_not_rebuilt(tmp_path, monkeypatch) -> None:
    settings, store, bm25, graph = _setup(tmp_path)
    chunks = index_manager.load_document_chunks(settings)
    store.add_chunks(chunks)
    bm25.index_chunks(chunks)
    monkeypatch.setattr(index_manager, "rebuild_index", lambda *a, **k: pytest.fail("must not rebuild"))
    assert index_manager.ensure_index_current(settings, store, bm25, graph) == "adopted"
    assert index_manager.read_fingerprint(settings.get_resolved_vectorstore_dir()) == index_manager.current_fingerprint(settings)


def test_changed_keys_names_what_differs() -> None:
    assert index_manager.changed_keys({"a": 1, "b": 2}, {"a": 1, "b": 3, "c": 4}) == ["b", "c"]


# ---------------------------------------------------------------- /ask log and /metrics


def _result(score: float = 3.0) -> SearchResult:
    return SearchResult(
        chunk_id="c1", content="Employees receive 24 days.", source="Leave_Policy_v2.pdf", page=2, section="Annual Leave",
        score=score, rank=1, version="2.0", effective_date="2025-04-01", doc_id="leave_policy",
    )


@pytest.fixture
def client(tmp_path, monkeypatch) -> TestClient:
    settings = Settings(base_dir=tmp_path, documents_dir=Path("documents"), vectorstore_dir=Path("vectorstore"),
                        ask_log_path=Path("logs/ask.jsonl"), relevance_score_threshold=0.1)
    monkeypatch.setattr(main_module, "get_settings", lambda: settings)
    main_module.ask_metrics.reset()
    return TestClient(main_module.app)


def _log_lines(tmp_path: Path) -> List[dict]:
    path = tmp_path / "logs" / "ask.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_ask_writes_one_json_line_per_call_and_metrics_summarise_them(client, tmp_path, monkeypatch) -> None:
    class Generator:
        replies = iter([
            "24 days (Leave_Policy_v2.pdf, page 2).",
            "I cannot answer based on internal documentation. Maybe (Leave_Policy_v2.pdf, page 2).",
        ])

        def generate(self, query, chunks):
            return next(self.replies)

    monkeypatch.setattr(main_module, "get_answer_generator", lambda: Generator())
    monkeypatch.setattr(main_module, "hybrid_search", lambda **kw: [_result()])
    client.post("/ask", json={"query": "How many leave days?"})            # answered
    client.post("/ask", json={"query": "Mixed reply question?"})          # model refuses with extra text
    monkeypatch.setattr(main_module, "hybrid_search", lambda **kw: [_result(-9.0)])
    client.post("/ask", json={"query": "Unrelated?", "mode": "hybrid_rerank"})  # gate refuses

    first, second, third = _log_lines(tmp_path)
    assert first["query"] == "How many leave days?" and first["mode"] == "hybrid_rerank"
    assert first["retrieved"] == [{"document": "Leave_Policy_v2.pdf", "page": 2, "score": 3.0, "version": "2.0"}]
    assert first["refused"] is False and first["mixed_refusal"] is False and first["generated"] is True
    assert first["latency_ms"] >= 0 and first["error"] is None and first["timestamp"]
    assert second["refused"] is True and second["mixed_refusal"] is True and second["refused_by"] == "model"
    assert third["refused"] is True and third["refused_by"] == "gate" and third["generated"] is False
    assert third["best_score"] == -9.0

    data = client.get("/metrics").json()
    assert data["request_count"] == 3 and data["refused_count"] == 2 and data["error_count"] == 0
    assert data["refusal_rate"] == pytest.approx(0.6667, abs=1e-4)
    assert data["median_latency_ms"] is not None


def test_failed_generation_is_logged_and_counted_as_error(client, tmp_path, monkeypatch) -> None:
    from backend.generation.answer_generator import OllamaUnavailableError

    class Down:
        def generate(self, query, chunks):
            raise OllamaUnavailableError("down")

    monkeypatch.setattr(main_module, "get_answer_generator", lambda: Down())
    monkeypatch.setattr(main_module, "hybrid_search", lambda **kw: [_result()])
    assert client.post("/ask", json={"query": "How many leave days?"}).status_code == 503
    (line,) = _log_lines(tmp_path)
    assert line["error"] == "OllamaUnavailableError" and line["refused"] is None
    data = client.get("/metrics").json()
    assert data["request_count"] == 1 and data["error_count"] == 1 and data["refusal_rate"] is None


def test_log_write_failure_never_breaks_the_request(client, monkeypatch) -> None:
    monkeypatch.setattr(main_module.ask_logger, "write", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("disk")))
    monkeypatch.setattr(main_module, "hybrid_search", lambda **kw: [_result(-9.0)])
    assert client.post("/ask", json={"query": "Unrelated?"}).status_code == 200


def test_request_logger_survives_an_unwritable_path(tmp_path) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("x")
    assert RequestLogger().write({"a": 1}, blocker / "child.jsonl") is False


def test_metrics_tracker_median_and_empty_state() -> None:
    tracker = MetricsTracker()
    assert tracker.snapshot()["median_latency_ms"] is None and tracker.snapshot()["refusal_rate"] is None
    for latency, refused in ((10, False), (30, True), (20, False)):
        tracker.record({"latency_ms": latency, "refused": refused, "error": None})
    snapshot = tracker.snapshot()
    assert snapshot["median_latency_ms"] == 20 and snapshot["refusal_rate"] == pytest.approx(0.3333, abs=1e-4)


# ---------------------------------------------------------------- MLflow


def test_mlflow_run_records_params_and_metrics_locally(tmp_path) -> None:
    mlflow = pytest.importorskip("mlflow")
    settings = Settings(base_dir=tmp_path, mlflow_dir=Path("mlruns"), mlflow_experiment="test-exp")
    params = evaluation_params(settings, dataset="questions.json", question_count=30, with_generation=False)
    retrieval = {"hybrid+rerank": {"hit@5": 1.0, "mrr": 0.9333, "refusal_accuracy": None, "questions": []}}
    metrics = evaluation_metrics(retrieval, {"hybrid+rerank_full": {"answer_correctness": 0.88}})
    assert metrics == {"hybrid_rerank.hit_at_5": 1.0, "hybrid_rerank.mrr": 0.9333, "full.answer_correctness": 0.88}

    run_id = log_evaluation_run(settings, params, metrics, run_name="unit-test")
    assert run_id
    run = mlflow.tracking.MlflowClient((tmp_path / "mlruns").resolve().as_uri()).get_run(run_id)
    for key in ("prompt_version", "group_context_by_document", "top_k", "model", "relevance_score_threshold"):
        assert key in run.data.params
    assert run.data.params["group_context_by_document"] == "False" and run.data.params["top_k"] == "5"
    assert run.data.metrics["hybrid_rerank.hit_at_5"] == 1.0


def test_mlflow_can_be_disabled(tmp_path) -> None:
    settings = Settings(base_dir=tmp_path, mlflow_enabled=False)
    assert log_evaluation_run(settings, {}, {}, "x") is None
    assert not (tmp_path / "mlruns").exists()


# ---------------------------------------------------------------- CI quality gate


def test_quality_gate_passes_and_fails_on_thresholds() -> None:
    settings = Settings(ci_min_hit_at_5=0.9, ci_min_mrr=0.8)
    good = {"hybrid+rerank": {"hit@5": 1.0, "mrr": 0.93}}
    assert check_thresholds(good, settings) == []
    low_hit = check_thresholds({"hybrid+rerank": {"hit@5": 0.85, "mrr": 0.93}}, settings)
    assert len(low_hit) == 1 and "Hit@5" in low_hit[0]
    both = check_thresholds({"hybrid+rerank": {"hit@5": 0.5, "mrr": 0.2}}, settings)
    assert len(both) == 2
    assert check_thresholds({}, settings)  # missing mode fails too


def test_ci_thresholds_default_below_the_recorded_baseline() -> None:
    baseline = json.loads((Path(__file__).resolve().parents[1] / "results" / "retrieval_only.json").read_text(encoding="utf-8"))
    measured = baseline["metrics"]["hybrid+rerank"]
    settings = Settings()
    assert settings.ci_min_hit_at_5 <= measured["hit@5"] and settings.ci_min_mrr <= measured["mrr"]
