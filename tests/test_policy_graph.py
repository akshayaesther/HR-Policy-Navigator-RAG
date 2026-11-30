"""Tests for cross-document policy graph extraction and version rebuilding."""

from pathlib import Path

from backend.config import Settings
from backend.models.document import DocumentChunk
from backend.retrieval.policy_graph import PolicyGraph


def make_chunk(
    chunk_id: str,
    source: str,
    doc_id: str,
    version: str,
    content: str,
    status: str = "active",
) -> DocumentChunk:
    return DocumentChunk(
        id=chunk_id,
        content=content,
        source=source,
        page=1,
        section="General",
        doc_id=doc_id,
        version=version,
        effective_date="2024-01-01",
        status=status,
    )


def test_graph_links_active_leave_version_and_rebuilds_superseding(tmp_path: Path) -> None:
    graph = PolicyGraph(tmp_path / "policy_graph.json")
    leave_v1 = make_chunk(
        "leave-v1",
        "Leave_Policy_v1.pdf",
        "leave_policy",
        "1.0",
        "Employees receive 20 annual leave days.",
        status="superseded",
    )
    leave_v2 = make_chunk(
        "leave-v2",
        "Leave_Policy_v2.pdf",
        "leave_policy",
        "2.0",
        "Employees receive 24 annual leave days.",
        status="active",
    )
    wfh = make_chunk(
        "wfh",
        "WFH_Policy.pdf",
        "wfh_policy",
        "1.0",
        "Unauthorized remote work is subject to the Annual Leave Policy.",
    )

    graph.rebuild([leave_v1, leave_v2, wfh])

    edges = graph.data["edges"]
    assert any(edge["source_chunk_id"] == "wfh" for edge in edges)
    wfh_edge = next(edge for edge in edges if edge["source_chunk_id"] == "wfh")
    assert wfh_edge["target_chunk_id"] == "leave-v2"
    assert wfh_edge["target_document"] == "Leave_Policy_v2.pdf"
    assert "leave-v1" not in graph.data["nodes"]

    reloaded = PolicyGraph(tmp_path / "policy_graph.json")
    assert reloaded.data["edges"] == edges
