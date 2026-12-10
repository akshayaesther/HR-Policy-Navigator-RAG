"""Which policy version was in effect on a date; shared by the search filter and the policy graph."""

from datetime import date
from typing import Iterable, Optional

from backend.embeddings.vector_store import version_key
from backend.models.document import DocumentChunk


def version_in_effect(family_chunks: Iterable[DocumentChunk], as_of_date: date) -> Optional[str]:
    """Version string of one policy family in effect on ``as_of_date``.

    The highest version whose effective date is on or before the date. Chunks without an
    effective date never count. Returns ``""`` for an unversioned dated document and ``None``
    when nothing in the family was in effect yet.
    """
    candidates = {
        (chunk.version or "", chunk.effective_date)
        for chunk in family_chunks
        if chunk.effective_date and chunk.effective_date <= as_of_date.isoformat()
    }
    if not candidates:
        return None
    return max(candidates, key=lambda item: version_key(item[0], item[1]))[0]
