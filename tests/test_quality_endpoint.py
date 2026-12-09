"""GET /quality reads the saved evaluation JSON and returns only numbers found in it."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import backend.main as main_module
from backend.config import Settings
from backend.evaluation.results_summary import build_quality_summary

REAL_RESULTS = Path(__file__).resolve().parent.parent / "results"


def _write(path: Path, metrics: dict) -> None:
    path.write_text(json.dumps({"mode": "x", "metrics": metrics}), encoding="utf-8")


def _row(hit, mrr, refusal=None, n=2):
    return {"hit@5": hit, "mrr": mrr, "refusal_accuracy": refusal, "questions": [{}] * n}


def test_summary_returns_saved_numbers_unchanged(tmp_path: Path) -> None:
    _write(tmp_path / "retrieval_only.json", {
        "dense-only": _row(0.92, 0.82), "BM25-only": _row(0.96, 0.9),
        "hybrid": _row(0.96, 0.9133), "hybrid+rerank": _row(1.0, 0.9333, 0.9667),
    })
    _write(tmp_path / "full.json", {"hybrid+rerank_full": {
        **_row(1.0, 0.9333, 0.9), "answer_correctness": 0.88, "generation_errors": 0, "average_latency_ms": 71870.38}})
    summary = build_quality_summary(tmp_path)
    original = summary["datasets"][0]
    assert [r["mode"] for r in original["retrieval"]] == ["dense-only", "BM25-only", "hybrid", "hybrid+rerank"]
    assert original["retrieval"][3] == {"mode": "hybrid+rerank", "hit_at_5": 1.0, "mrr": 0.9333, "gate_refusal_accuracy": 0.9667}
    assert original["full_pipeline"]["refusal_accuracy"] == 0.9
    assert original["full_pipeline"]["answer_correctness"] == 0.88
    assert original["question_count"] == 2
    assert "Small test sets" in summary["note"]


def test_missing_or_broken_files_give_empty_parts_not_errors(tmp_path: Path) -> None:
    (tmp_path / "full.json").write_text("not json", encoding="utf-8")
    summary = build_quality_summary(tmp_path)
    for dataset in summary["datasets"]:
        assert dataset["retrieval"] == [] and dataset["full_pipeline"] is None


@pytest.mark.skipif(not (REAL_RESULTS / "retrieval_only.json").exists(), reason="saved results not present")
def test_real_saved_results_match_the_files() -> None:
    saved = json.loads((REAL_RESULTS / "retrieval_only.json").read_text(encoding="utf-8"))["metrics"]
    rows = {r["mode"]: r for r in build_quality_summary(REAL_RESULTS)["datasets"][0]["retrieval"]}
    for mode in rows:
        assert rows[mode]["hit_at_5"] == saved[mode]["hit@5"]
        assert rows[mode]["mrr"] == saved[mode]["mrr"]


def test_endpoint_is_read_only_and_serves_the_summary(tmp_path: Path, monkeypatch) -> None:
    _write(tmp_path / "retrieval_only.json", {"hybrid": _row(0.5, 0.25)})
    settings = Settings(base_dir=tmp_path, results_dir=Path("."))
    monkeypatch.setattr(main_module, "get_settings", lambda: settings)
    client = TestClient(main_module.app)
    data = client.get("/quality").json()
    assert data["datasets"][0]["retrieval"][0]["hit_at_5"] == 0.5
    assert client.post("/quality").status_code == 405
    assert client.delete("/quality").status_code == 405
