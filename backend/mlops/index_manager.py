"""Remember which configuration built the index, and rebuild it automatically when that changes.

``index_config.json`` is stored in the vector-store directory beside the Chroma and BM25 files. It
records the settings that change what is *inside* the index: the embedding model, the chunk size and
overlap, and the collection name. At startup ``ensure_index_current`` compares it with the current
settings and rebuilds the index from the documents folder when they differ.

Rules:
- fingerprint matches -> nothing happens;
- fingerprint differs -> rebuild (and write the new fingerprint);
- no fingerprint and an empty index -> build from the documents folder;
- no fingerprint and a non-empty index (built before this feature) -> adopt the current config
  without rebuilding, because the old configuration cannot be known.
"""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.config import Settings
from backend.embeddings.vector_store import ChromaVectorStore
from backend.ingestion.document_loader import DocumentLoader
from backend.ingestion.policy_metadata import add_policy_metadata, derive_doc_id, extract_policy_metadata, file_sha256
from backend.ingestion.policy_registry import PolicyRegistry
from backend.models.document import DocumentChunk
from backend.retrieval.bm25_index import BM25Index
from backend.retrieval.policy_graph import PolicyGraph

logger = logging.getLogger(__name__)

FINGERPRINT_FILE = "index_config.json"
SUPPORTED_SUFFIXES = (".pdf", ".md")


def current_fingerprint(settings: Settings) -> Dict[str, Any]:
    """The settings that decide what the index contains."""
    return {
        "embedding_model_name": settings.embedding_model_name,
        "chunk_size": settings.chunk_size,
        "chunk_overlap": settings.chunk_overlap,
        "chroma_collection_name": settings.chroma_collection_name,
    }


def read_fingerprint(directory: Path) -> Optional[Dict[str, Any]]:
    """Return the stored fingerprint, or None when missing or unreadable."""
    path = Path(directory) / FINGERPRINT_FILE
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data.get("config") if isinstance(data, dict) else None


def write_fingerprint(directory: Path, settings: Settings, chunk_count: int) -> None:
    """Store the fingerprint (plus build time and chunk count, for information only)."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    payload = {
        "config": current_fingerprint(settings),
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "chunk_count": chunk_count,
    }
    (directory / FINGERPRINT_FILE).write_text(json.dumps(payload, indent=2), encoding="utf-8")


def changed_keys(stored: Dict[str, Any], current: Dict[str, Any]) -> List[str]:
    """Names of the fingerprint entries whose values differ."""
    return sorted(key for key in set(stored) | set(current) if stored.get(key) != current.get(key))


def _assign_status(chunks: List[DocumentChunk]) -> None:
    """Latest version of each policy family is active; older ones are superseded."""
    families: Dict[str, List[DocumentChunk]] = {}
    for chunk in chunks:
        families.setdefault(chunk.doc_id or chunk.source, []).append(chunk)

    def key(chunk: DocumentChunk):
        parts = tuple(int(p) for p in (chunk.version or "").split(".") if p.isdigit())
        return parts, chunk.effective_date or ""

    for members in families.values():
        latest = max(key(chunk) for chunk in members)
        for chunk in members:
            chunk.status = "active" if key(chunk) == latest else "superseded"


def load_document_chunks(settings: Settings) -> List[DocumentChunk]:
    """Chunk every document in the documents folder, attaching the same policy metadata as an upload."""
    documents_dir = settings.get_resolved_documents_dir()
    registry = PolicyRegistry(documents_dir)
    registered = {document.filename: document for document in registry.list_documents()}
    loader = DocumentLoader(chunk_size=settings.chunk_size, chunk_overlap=settings.chunk_overlap)
    all_chunks: List[DocumentChunk] = []
    paths = sorted(p for p in documents_dir.glob("*") if p.is_file() and p.suffix.lower() in SUPPORTED_SUFFIXES)
    for path in paths:
        chunks, _ = loader.load_and_chunk(path)
        known = registered.get(path.name)
        if known is not None:
            doc_id, version, effective = known.doc_id, known.version, known.effective_date
        else:
            extracted = extract_policy_metadata("\n".join(chunk.content for chunk in chunks))
            doc_id, version, effective = derive_doc_id(path.name), extracted["version"], extracted["effective_date"]
        add_policy_metadata(chunks, doc_id=doc_id, version=version, effective_date=effective, file_hash=file_sha256(path))
        all_chunks.extend(chunks)
    _assign_status(all_chunks)
    return all_chunks


def rebuild_index(
    settings: Settings,
    vector_store: ChromaVectorStore,
    bm25: BM25Index,
    graph: Optional[PolicyGraph] = None,
) -> int:
    """Empty both indexes and fill them again from the documents folder; return the chunk count."""
    chunks = load_document_chunks(settings)
    vector_store.clear()
    bm25.chunks, bm25.corpus_tokens, bm25.bm25 = [], [], None
    vector_store.add_chunks(chunks)
    bm25.index_chunks(chunks, persist=True)
    if graph is not None:
        graph.rebuild(chunks)
    write_fingerprint(settings.get_resolved_vectorstore_dir(), settings, len(chunks))
    return len(chunks)


def ensure_index_current(
    settings: Settings,
    vector_store: ChromaVectorStore,
    bm25: BM25Index,
    graph: Optional[PolicyGraph] = None,
) -> str:
    """Rebuild the index when its stored configuration differs. Returns what was done:
    ``"unchanged"``, ``"rebuilt"``, ``"built"`` or ``"adopted"``."""
    directory = settings.get_resolved_vectorstore_dir()
    current = current_fingerprint(settings)
    stored = read_fingerprint(directory)
    has_index = vector_store.count() > 0 or bm25.is_indexed()
    # Repair a graph that is out of step with the index (old format, or written by something else).
    if graph is not None and bm25.is_indexed() and graph.is_stale(bm25.chunks):
        logger.warning("Policy graph does not match the index; rebuilding the graph.")
        graph.rebuild(bm25.chunks)
    if stored == current:
        return "unchanged"
    if stored is None and has_index:
        write_fingerprint(directory, settings, vector_store.count())
        logger.warning("Index has no stored configuration (built before index_config.json); adopting the current one.")
        return "adopted"
    if stored is None:
        action = "built"
        logger.info("No index found; building it from %s.", settings.get_resolved_documents_dir())
    else:
        action = "rebuilt"
        logger.warning("Index configuration changed (%s); rebuilding.", ", ".join(changed_keys(stored, current)))
    rebuild_index(settings, vector_store, bm25, graph)
    return action
