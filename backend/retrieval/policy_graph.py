"""Lightweight persisted graph of cross-document policy relationships."""

import json
import re
from datetime import date
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from backend.config import get_settings
from backend.models.document import DocumentChunk
from backend.models.search import SearchResult
from backend.retrieval.version_selection import version_in_effect


RELATION_PATTERNS = (
    ("override", re.compile(r"\b(?:overrides?|takes?\s+precedence)\b", re.I)),
    ("subject_to", re.compile(r"\bsubject\s+to\s+(?:the\s+)?([A-Za-z][A-Za-z0-9 _.-]*?)(?:\bPolicy\b|policy\b)", re.I)),
    ("as_per", re.compile(r"\bas\s+per\s+(?:the\s+)?([A-Za-z][A-Za-z0-9 _.-]*?)(?:\bPolicy\b|policy\b)", re.I)),
    ("see", re.compile(r"\bsee\s+(?:Section\s+\S+\s+(?:of\s+)?)?(?:the\s+)?([A-Za-z][A-Za-z0-9 _.-]*?)(?:\bPolicy\b|policy\b)", re.I)),
    ("notwithstanding", re.compile(r"\bnotwithstanding\b", re.I)),
)


def _policy_terms(doc_id: str, source: str) -> Tuple[str, ...]:
    terms: List[str] = [doc_id.replace("_", " ")]
    stem = source.rsplit(".", 1)[0]
    stem = re.sub(r"(?:[_\s.-]+v\d+(?:[._-]\d+)*)$", "", stem, flags=re.I)
    terms.append(stem.replace("_", " ").replace("-", " ").lower())
    normalized = terms[-1].replace("policy", "").strip()
    if normalized:
        terms.append(normalized)
    return tuple(dict.fromkeys(term.lower() for term in terms if term))


def _resolve_target(text: str, chunk: DocumentChunk, candidates: Iterable[DocumentChunk]) -> Optional[DocumentChunk]:
    lower = text.lower()
    for candidate in candidates:
        if candidate.id == chunk.id:
            continue
        terms = _policy_terms(candidate.doc_id or "", candidate.source)
        if any(term in lower for term in terms if len(term) >= 3):
            return candidate
    return None


def _find_links(chunk: DocumentChunk, active_chunks: List[DocumentChunk]) -> List[Dict[str, str]]:
    links: List[Dict[str, str]] = []
    for relation, pattern in RELATION_PATTERNS:
        matches = list(pattern.finditer(chunk.content))
        for match in matches:
            target = _resolve_target(match.group(0) + " " + chunk.content, chunk, active_chunks)
            if target is not None:
                links.append({
                    "target_chunk_id": target.id,
                    "relation": relation,
                })
    return links


def _build_edges(chunks: List[DocumentChunk]) -> List[Dict[str, Any]]:
    """Link every chunk to the policies it refers to, choosing targets from ``chunks`` only."""
    by_id = {chunk.id: chunk for chunk in chunks}
    return [
        {
            "source_chunk_id": chunk.id,
            "target_chunk_id": link["target_chunk_id"],
            "source_document": chunk.source,
            "target_document": by_id[link["target_chunk_id"]].source,
            "relation": link["relation"],
        }
        for chunk in chunks
        for link in _find_links(chunk, chunks)
    ]


class PolicyGraph:
    """Persist active-policy chunk links in a small JSON adjacency map."""

    def __init__(self, graph_path: Optional[Path] = None) -> None:
        settings = get_settings()
        self.graph_path = graph_path or (
            settings.get_resolved_vectorstore_dir() / "policy_graph.json"
        )
        self.graph_path.parent.mkdir(parents=True, exist_ok=True)
        self.data: Dict[str, Any] = {"nodes": {}, "edges": []}
        self.load()

    def load(self) -> bool:
        if not self.graph_path.exists():
            return False
        try:
            with self.graph_path.open("r", encoding="utf-8") as graph_file:
                loaded = json.load(graph_file)
            if not isinstance(loaded, dict):
                return False
            self.data = loaded
            return True
        except (json.JSONDecodeError, OSError):
            return False

    def save(self) -> None:
        self.graph_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = self.graph_path.with_suffix(".json.tmp")
        with temporary_path.open("w", encoding="utf-8") as graph_file:
            json.dump(self.data, graph_file, indent=2)
        temporary_path.replace(self.graph_path)

    def rebuild(self, chunks: Iterable[DocumentChunk]) -> None:
        """Rebuild links from the active chunk set, excluding superseded documents."""
        all_chunks = list(chunks)
        active_chunks = [chunk for chunk in all_chunks if chunk.status == "active"]
        nodes = {
            chunk.id: chunk.model_dump(mode="json")
            for chunk in active_chunks
        }
        # Superseded chunks are kept apart: only dated (as_of_date) expansion may use them.
        superseded = {
            chunk.id: chunk.model_dump(mode="json")
            for chunk in all_chunks
            if chunk.status != "active"
        }
        self.data = {
            "nodes": nodes,
            "edges": _build_edges(active_chunks),
            "superseded_nodes": superseded,
        }
        self.save()

    def is_stale(self, chunks: Iterable[DocumentChunk]) -> bool:
        """True when the saved graph does not hold exactly the indexed chunks.

        Also true for a file written before superseded chunks were stored.
        """
        if "superseded_nodes" not in self.data:
            return True
        saved = {**self.data["superseded_nodes"], **self.data.get("nodes", {})}
        return saved != {chunk.id: chunk.model_dump(mode="json") for chunk in chunks}

    def _graph_in_effect(self, as_of_date: date) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        """Nodes and edges built only from the policy versions in effect on ``as_of_date``."""
        every_node = {**self.data.get("superseded_nodes", {}), **self.data.get("nodes", {})}
        families: Dict[str, List[DocumentChunk]] = {}
        for node in every_node.values():
            chunk = DocumentChunk(**node)
            if chunk.doc_id:
                families.setdefault(chunk.doc_id, []).append(chunk)

        eligible: List[DocumentChunk] = []
        for chunks in families.values():
            version = version_in_effect(chunks, as_of_date)
            if version is None:
                continue
            eligible.extend(chunk for chunk in chunks if not version or chunk.version == version)
        return {chunk.id: every_node[chunk.id] for chunk in eligible}, _build_edges(eligible)

    def expand(
        self,
        results: List[SearchResult],
        cap: Optional[int] = None,
        as_of_date: Optional[date] = None,
    ) -> Tuple[List[SearchResult], List[Dict[str, str]]]:
        """Add unique one-hop linked chunks and describe every link used.

        With ``as_of_date`` the links are resolved among the versions in effect on that date,
        the same selection the initial search applies; without it, among active versions.
        """
        cap = cap if cap is not None else get_settings().graph_expanded_chunk_cap
        expanded = list(results)
        seen = {result.chunk_id for result in results}
        links_used: List[Dict[str, str]] = []
        if as_of_date is None:
            nodes, edges = self.data.get("nodes", {}), self.data.get("edges", [])
        else:
            nodes, edges = self._graph_in_effect(as_of_date)

        for source in results:
            for edge in edges:
                if edge["source_chunk_id"] != source.chunk_id:
                    continue
                target_id = edge["target_chunk_id"]
                if target_id in seen:
                    continue
                node = nodes.get(target_id)
                if not node:
                    continue
                if len(expanded) >= cap:
                    break
                seen.add(target_id)
                chunk = DocumentChunk(**node)
                expanded.append(SearchResult(
                    chunk_id=chunk.id,
                    content=chunk.content,
                    source=chunk.source,
                    page=chunk.page,
                    category=chunk.category,
                    section=chunk.section,
                    chunk_type=chunk.chunk_type,
                    extraction_method=chunk.extraction_method,
                    score=0.5,
                    rank=len(expanded) + 1,
                    doc_id=chunk.doc_id,
                    version=chunk.version,
                    effective_date=chunk.effective_date,
                    status=chunk.status,
                    file_hash=chunk.file_hash,
                    metadata={**chunk.to_metadata(), "graph_expanded": True},
                ))
                links_used.append(edge)
            if len(expanded) >= cap:
                break
        return expanded, links_used

    def identify_policies(self, query: str) -> List[str]:
        """Identify policy families mentioned by a natural-language query."""
        lower = query.lower()
        matches: List[str] = []
        for chunk_data in self.data.get("nodes", {}).values():
            doc_id = str(chunk_data.get("doc_id") or "")
            source = str(chunk_data.get("source") or "")
            for term in _policy_terms(doc_id, source):
                if len(term) >= 3 and term in lower:
                    matches.append(doc_id)
                    break
        return list(dict.fromkeys(matches))


def get_policy_graph() -> PolicyGraph:
    """Get a graph instance backed by the configured vector-store directory."""
    return PolicyGraph()


def search_across_documents(
    search_fn,
    query: str,
    *,
    mode: str,
    filters: Optional[Dict[str, Any]],
    top_k: Optional[int],
    as_of_date: Any,
    graph: Optional["PolicyGraph"] = None,
) -> Tuple[List[SearchResult], List[Dict[str, str]]]:
    """Retrieve one primary pool, optionally retrieve policy sub-queries, then expand links."""
    if graph is None:
        graph = get_policy_graph()
    primary = search_fn(
        query=query,
        mode=mode,
        filters=filters,
        top_k=top_k,
        as_of_date=as_of_date,
    )
    result_by_id = {result.chunk_id: result for result in primary}

    policy_ids = graph.identify_policies(query)
    if len(policy_ids) >= 2:
        for policy_id in policy_ids:
            sub_query = f"{query} policy={policy_id}"
            sub_results = search_fn(
                query=sub_query,
                mode=mode,
                filters=filters,
                top_k=top_k,
                as_of_date=as_of_date,
            )
            for result in sub_results:
                if result.chunk_id not in result_by_id:
                    result_by_id[result.chunk_id] = result

    merged = list(result_by_id.values())
    for rank, result in enumerate(merged, start=1):
        result.rank = rank
    merged, links = graph.expand(merged, as_of_date=as_of_date)
    return merged, links
