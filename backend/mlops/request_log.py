"""Structured JSON logging for /ask and the numbers behind GET /metrics.

``RequestLogger`` appends one JSON object per line to a log file (JSON Lines). ``MetricsTracker``
keeps counters in memory for the running process (they reset when the server restarts); the log
file is the permanent record. Neither may ever break an /ask call, so write errors are swallowed.
"""

import json
import logging
import statistics
import threading
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional

from backend.models.api import AskRequest
from backend.pipeline import PipelineOutcome

logger = logging.getLogger(__name__)

MAX_LATENCY_SAMPLES = 10_000


def build_record(
    request: AskRequest,
    outcome: Optional[PipelineOutcome],
    latency_ms: float,
    model: str,
    error: Optional[str] = None,
) -> Dict[str, Any]:
    """One log record for one /ask call (``outcome`` is None when the call failed with ``error``)."""
    record: Dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "query": request.query,
        "mode": request.mode,
        "top_k": request.top_k,
        "as_of_date": request.as_of_date.isoformat() if request.as_of_date else None,
        "model": model,
        "latency_ms": round(latency_ms, 1),
        "error": error,
    }
    if outcome is None:
        record.update(
            retrieved=[], best_score=None, refused=None, refused_by=None, mixed_refusal=None,
            generated=False, unverified_citations=0,
        )
        return record
    response = outcome.response
    refused_by = None
    if response.refused:
        refused_by = "gate" if outcome.decision.refuse else "model"
    record.update(
        retrieved=[
            {"document": c.document, "page": c.page, "score": round(c.score, 4), "version": c.version}
            for c in response.retrieved_chunks
        ],
        best_score=outcome.decision.best_score,
        refused=response.refused,
        refused_by=refused_by,
        mixed_refusal=outcome.mixed_refusal,
        generated=outcome.generated,
        unverified_citations=len(response.unverified_citations),
    )
    return record


class RequestLogger:
    """Append JSON Lines to a log file (the path is passed per write, or set once on the logger)."""

    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = Path(path) if path else None
        self._lock = threading.Lock()

    def write(self, record: Dict[str, Any], path: Optional[Path] = None) -> bool:
        """Append one record to ``path`` (default: the logger's own); return False instead of raising."""
        target = Path(path) if path else self.path
        if target is None:
            return False
        try:
            with self._lock:
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("a", encoding="utf-8") as log_file:
                    log_file.write(json.dumps(record, ensure_ascii=False) + "\n")
            return True
        except OSError as exc:
            logger.warning("Could not write the /ask log %s: %s", target, exc)
            return False


class MetricsTracker:
    """In-memory request statistics for GET /metrics."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        self.request_count = 0
        self.error_count = 0
        self.refused_count = 0
        self._latencies: Deque[float] = deque(maxlen=MAX_LATENCY_SAMPLES)

    def record(self, record: Dict[str, Any]) -> None:
        with self._lock:
            self.request_count += 1
            if record.get("error"):
                self.error_count += 1
                return
            self._latencies.append(float(record["latency_ms"]))
            self.refused_count += bool(record.get("refused"))

    def snapshot(self) -> Dict[str, Any]:
        """Counts, median latency (ms) and refusal rate over the calls that completed."""
        with self._lock:
            latencies: List[float] = list(self._latencies)
            completed = self.request_count - self.error_count
            return {
                "request_count": self.request_count,
                "error_count": self.error_count,
                "refused_count": self.refused_count,
                "median_latency_ms": round(statistics.median(latencies), 1) if latencies else None,
                "refusal_rate": round(self.refused_count / completed, 4) if completed else None,
            }
