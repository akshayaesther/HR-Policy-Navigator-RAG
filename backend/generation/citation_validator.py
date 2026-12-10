"""Check that the citations in a generated answer point at chunks that were actually sent to the model.

Every way of naming a document (its file name, its title, its printed document code such as
``POL-HR-LEAVE-002``, or a title found in chunk metadata) is mapped to one canonical document ID
(the lower-cased file name) through a ``DocumentRegistry``. A citation is *invalid* when:

- it names a document that is not among the documents in the context (including documents that do
  not exist at all, e.g. a fictional ``Sample_Travel.pdf`` copied from a prompt example, or a title
  that matches no known document), or
- it gives a page that the context does not contain for that document, or, when no document is
  attached to the page number, for any document in the context.

A title shared by several documents (``Enterprise Leave & Absence Policy`` is the title of v1 and a
prefix of v2's) is accepted when at least one of them, with that page, was in the context. The
longest alias is matched first, so the "(Revised)" title resolves to v2 only.

Short names ("Code of Conduct", "Leave Policy"), derived from the file name and the title, count
only when written capitalised like a name and when that document was in the context; otherwise they
are ignored, never reported, because "the leave policy" is also ordinary English.

The validator only reads text; it never changes the answer.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

from backend.models.search import SearchResult

_DOC = r"[A-Za-z0-9][A-Za-z0-9_\-]*(?:\.[A-Za-z0-9_\-]+)*\.(?:pdf|md)"
_PAGE_WORD = r"(?:pages?|pp?\.?)"
_NUMBERS = r"\d+(?:\s*(?:,|and|&|-|–|to)\s*\d+)*"
_DOC_RE = re.compile(_DOC, re.IGNORECASE)
# The page follows its document closely: "Doc.pdf, page 2", "Title" on Page 1, "X; Page: 2".
_PAGE_AFTER_RE = re.compile(rf"\W{{0,6}}(?:on\s+|at\s+)?{_PAGE_WORD}\s*:?\s*(?P<pages>{_NUMBERS})", re.IGNORECASE)
_PAGE_RE = re.compile(rf"\b{_PAGE_WORD}\s*:?\s*(?P<pages>{_NUMBERS})", re.IGNORECASE)
# Names the model writes after a label, which must resolve to a known document.
_LABELLED_RE = (
    re.compile(r"\bDocument\s*:\s*(?P<name>[^;\n\]]+?)\s*(?:;|\n|\]|$)", re.IGNORECASE),
    re.compile(r"\bdocument\s+[\"“](?P<name>[^\"”]+)[\"”]", re.IGNORECASE),
)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _short_names(stem: str, titles: Iterable[str]) -> Set[str]:
    """Everyday forms of a name: the file name spelled with spaces, the title without its prefix."""
    unversioned = re.sub(r"[_\s.-]+v\d+(?:[._-]\d+)*$", "", stem)
    names = {_norm(re.sub(r"[_-]+", " ", unversioned))}
    for title in titles:
        plain = _norm(re.sub(r"\([^)]*\)", " ", title or ""))
        plain = re.sub(r"^(?:enterprise|employee) ", "", plain)
        names.update({plain, plain.replace("&", "and")})
    return {name for name in names if " " in name}


def _written_as_name(text: str) -> bool:
    return all(word[0].isupper() for word in text.split() if word.lower() not in {"of", "and", "&", "-"})


class DocumentRegistry:
    """Maps every alias of a document (file name, title, document code) to its canonical ID."""

    def __init__(self) -> None:
        self.aliases: Dict[str, Set[str]] = {}
        self.short_names: Dict[str, Set[str]] = {}

    def register(self, filename: str, names: Iterable[str] = ()) -> None:
        canonical = filename.lower()
        stem = canonical.rsplit(".", 1)[0]
        names = list(names)
        for short in _short_names(stem, names):
            self.short_names.setdefault(short, set()).add(canonical)
        for alias in (canonical, stem, *names):
            alias = _norm(alias or "")
            if len(alias) >= 4:
                self.aliases.setdefault(alias, set()).add(canonical)

    @classmethod
    def from_directory(cls, documents_dir: Path) -> "DocumentRegistry":
        """Register every PDF/Markdown file with its metadata title, heading and document code."""
        registry = cls()
        for path in sorted(Path(documents_dir).glob("*")):
            if path.suffix.lower() == ".pdf":
                registry.register(path.name, pdf_titles(path))
            elif path.suffix.lower() == ".md":
                registry.register(path.name)
        return registry

    def with_chunks(self, chunks: Sequence[SearchResult]) -> "DocumentRegistry":
        """A copy that also knows the file names and any ``title`` metadata of the given chunks."""
        merged = DocumentRegistry()
        merged.aliases = {alias: set(ids) for alias, ids in self.aliases.items()}
        merged.short_names = {name: set(ids) for name, ids in self.short_names.items()}
        for chunk in chunks:
            title = chunk.metadata.get("title") or chunk.metadata.get("document_title")
            merged.register(chunk.source, [title] if title else [])
        return merged


def pdf_titles(path: Path) -> List[str]:
    """Title candidates of a PDF: embedded title, printed heading on page 1, printed document code."""
    import fitz  # PyMuPDF, already an ingestion dependency

    titles: List[str] = []
    with fitz.open(path) as document:
        meta = (document.metadata or {}).get("title") or ""
        if meta and meta.lower() not in {"(anonymous)", "untitled"} and _norm(meta) != _norm(path.stem):
            titles.append(meta)
        lines = [l.strip() for l in (document[0].get_text() if len(document) else "").splitlines() if l.strip()]
    if lines:
        titles.append(lines[0])
        if lines[0].endswith("-") and len(lines) > 1:  # heading wrapped over two lines
            titles.append(f"{lines[0].rstrip('-').strip()} - {lines[1]}")
    for line in lines[:3]:
        code = re.search(r"Document ID:\s*([A-Z0-9-]+)", line)
        if code:
            titles.append(code.group(1))
    return titles


@dataclass
class CitationCheck:
    """Outcome of validating one answer's citations."""

    valid: bool
    invalid_documents: List[str] = field(default_factory=list)
    invalid_pages: List[str] = field(default_factory=list)  # "Doc.pdf p.9" or "p.9"
    cited_documents: List[str] = field(default_factory=list)  # canonical file names cited
    # At least one document that was in the context is named without a wrong page next to it.
    has_valid_citation: bool = False

    @property
    def problems(self) -> List[str]:
        return [f"unknown or unsent document: {d}" for d in self.invalid_documents] + [
            f"page not in context: {p}" for p in self.invalid_pages
        ]


def _expand_pages(text: str) -> List[int]:
    """'2, 3' -> [2, 3]; '2-4' -> [2, 3, 4]; '2 and 5' -> [2, 5]."""
    pages: List[int] = []
    for part in re.split(r"\s*(?:,|and|&)\s*", text.strip(), flags=re.IGNORECASE):
        bounds = [int(n) for n in re.findall(r"\d+", part)]
        if len(bounds) == 2 and 0 < bounds[1] - bounds[0] <= 50:
            pages.extend(range(bounds[0], bounds[1] + 1))
        else:
            pages.extend(bounds)
    return pages


def _find_mentions(
    answer: str, aliases: Dict[str, Set[str]], taken: Iterable[Tuple[int, int]] = ()
) -> List[Tuple[int, int, str, Set[str]]]:
    """Non-overlapping (start, end, text, canonical IDs) of known aliases; longest alias first."""
    lowered = answer.lower()
    claimed: List[Tuple[int, int]] = list(taken)
    found = []
    for alias in sorted(aliases, key=len, reverse=True):
        for match in re.finditer(rf"(?<![A-Za-z0-9]){re.escape(alias)}(?![A-Za-z0-9])", lowered):
            span = match.span()
            if any(span[0] < end and start < span[1] for start, end in claimed):
                continue
            claimed.append(span)
            found.append((span[0], span[1], answer[span[0]:span[1]], aliases[alias]))
    return sorted(found)


def _short_mentions(
    answer: str,
    short_names: Dict[str, Set[str]],
    taken: Iterable[Tuple[int, int]],
    in_context: Set[str],
) -> List[Tuple[int, int, str, Set[str]]]:
    """Capitalised short names of documents in the context, including a following "document"."""
    found = []
    for start, end, text, candidates in _find_mentions(answer, short_names, taken):
        if candidates & in_context and _written_as_name(text):
            suffix = re.compile(r"\s+(?:document|policy)\b", re.IGNORECASE).match(answer, end)
            found.append((start, suffix.end() if suffix else end, text, candidates))
    return found


def validate_citations(
    answer: str,
    chunks: Sequence[SearchResult],
    registry: Optional[DocumentRegistry] = None,
) -> CitationCheck:
    """Validate every cited document and page in ``answer`` against the chunks sent to the model."""
    pages_by_doc: Dict[str, Set[int]] = {}
    for chunk in chunks:
        pages_by_doc.setdefault(chunk.source.lower(), set()).add(chunk.page)
    all_pages = {page for pages in pages_by_doc.values() for page in pages}
    known = (registry or DocumentRegistry()).with_chunks(chunks)

    mentions = _find_mentions(answer, known.aliases)
    mentions += _short_mentions(
        answer, known.short_names, [(s, e) for s, e, _, _ in mentions], set(pages_by_doc)
    )
    mentions.sort()
    invalid_docs: List[str] = []
    invalid_pages: List[str] = []
    cited: List[str] = []
    page_spans: List[Tuple[int, int]] = []
    has_valid_citation = False

    for start, end, text, candidates in mentions:
        in_context = candidates & set(pages_by_doc)
        if not in_context:
            invalid_docs.append(text)
            continue
        cited.extend(sorted(in_context))
        page_match = _PAGE_AFTER_RE.match(answer, end)
        wrong_pages = len(invalid_pages)
        if page_match:
            page_spans.append(page_match.span("pages"))
            allowed = set().union(*(pages_by_doc[d] for d in in_context))
            for page in _expand_pages(page_match.group("pages")):
                if page not in allowed:
                    invalid_pages.append(f"{text} p.{page}")
        has_valid_citation = has_valid_citation or len(invalid_pages) == wrong_pages

    # File names that match no known document at all (invented), and labelled names that resolve to nothing.
    claimed = [(s, e) for s, e, _, _ in mentions]
    overlaps = lambda a, b: any(a < end and start < b for start, end in claimed)
    for match in _DOC_RE.finditer(answer):
        if not overlaps(*match.span()):
            invalid_docs.append(match.group(0))
    for pattern in _LABELLED_RE:
        for match in pattern.finditer(answer):
            if not overlaps(*match.span("name")):
                invalid_docs.append(match.group("name").strip())

    for match in _PAGE_RE.finditer(answer):
        if any(start <= match.start("pages") < end for start, end in page_spans):
            continue
        for page in _expand_pages(match.group("pages")):
            if page not in all_pages:
                invalid_pages.append(f"p.{page}")

    invalid_docs = list(dict.fromkeys(invalid_docs))
    invalid_pages = list(dict.fromkeys(invalid_pages))
    return CitationCheck(
        valid=not invalid_docs and not invalid_pages,
        invalid_documents=invalid_docs,
        invalid_pages=invalid_pages,
        cited_documents=list(dict.fromkeys(cited)),
        has_valid_citation=has_valid_citation,
    )
