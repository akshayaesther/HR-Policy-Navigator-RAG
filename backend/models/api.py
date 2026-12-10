"""Request and response models for the public API."""

from datetime import date
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from backend.models.search import RetrievalMode


class AskRequest(BaseModel):
    """Question and retrieval options supplied to the answer endpoint."""

    query: str = Field(min_length=1, max_length=4000)
    mode: RetrievalMode = "hybrid_rerank"
    filters: Optional[Dict[str, Any]] = None
    top_k: Optional[int] = Field(default=None, ge=1, le=20)
    as_of_date: Optional[date] = None
    model_choice: Optional[Literal["accurate", "fast"]] = Field(
        default=None,
        description="Pick the allowed accurate or fast model; omit to use the configured default model",
    )


class Citation(BaseModel):
    """Source location backing an answer."""

    document: str
    page: int
    section: str
    version: Optional[str] = None
    effective_date: Optional[date] = None


class RetrievedChunk(BaseModel):
    """Retrieved context and relevance score returned for transparency."""

    chunk_id: str
    content: str
    document: str
    page: int
    section: str
    score: float
    rank: int
    doc_id: Optional[str] = None
    version: Optional[str] = None
    effective_date: Optional[date] = None


class GraphLink(BaseModel):
    """A one-hop relationship used to expand retrieved policy context."""

    source_chunk_id: str
    target_chunk_id: str
    source_document: str
    target_document: str
    relation: str


class AskResponse(BaseModel):
    """Answer, citations, retrieval evidence, and request diagnostics."""

    answer: str
    citations: List[Citation]
    retrieved_chunks: List[RetrievedChunk]
    mode: RetrievalMode
    latency_ms: float
    refused: bool
    mixed_refusal: bool = Field(
        default=False,
        description="Refused, but the model added an explanation; the sources are related material, not support",
    )
    cited_documents: List[str] = Field(
        default_factory=list,
        description="Lower-cased file names of documents the answer cited that were in the context sent to the model",
    )
    unverified: bool = Field(
        default=False,
        description="The answer states something but cites no document and page that were in the context; "
        "always false for refusals",
    )
    model: Optional[str] = Field(default=None, description="Ollama model that generated the reply, if one was called")
    links_used: List[GraphLink] = Field(default_factory=list)
    unverified_citations: List[str] = Field(
        default_factory=list,
        description="Cited documents/pages in the answer that were not in the chunks sent to the model",
    )


class DocumentInfo(BaseModel):
    """A PDF or Markdown document available to the retrieval system."""

    id: str
    filename: str
    size_bytes: int
    doc_id: str
    version: Optional[str] = None
    effective_date: Optional[date] = None
    status: str
    file_hash: str
    pages: Optional[int] = None


class DocumentUploadResponse(BaseModel):
    """Summary of a successfully ingested document."""

    id: str
    filename: str
    doc_id: str
    version: Optional[str] = None
    effective_date: Optional[date] = None
    status: str
    file_hash: str
    chunks_indexed: int
    skipped: bool = False


class PolicySectionChange(BaseModel):
    """Section-level difference between two policy versions."""

    section: str
    change: str


class PolicyChangesResponse(BaseModel):
    """Summary of section changes between the latest policy versions."""

    doc_id: str
    from_version: Optional[str] = None
    to_version: Optional[str] = None
    changes: List[PolicySectionChange]


class HealthResponse(BaseModel):
    """API health status."""

    status: str
    app: str
    environment: str
