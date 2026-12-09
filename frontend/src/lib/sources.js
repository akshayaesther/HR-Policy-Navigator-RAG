export const CITED_LABEL = "Cited in the answer";
export const ALSO_LABEL = "Also retrieved";
export const NONE_CITED_LABEL = "Retrieved sources (the answer did not cite a source)";

/**
 * Split an answer's sources into labelled groups.
 * "Cited" = documents the answer named that passed the backend citation check (`cited_documents`).
 * With no valid citation there is a single group, so nothing is presented as cited.
 */
export function groupSources(result) {
  const cited = new Set((result.cited_documents || []).map((d) => d.toLowerCase()));
  const all = result.citations || [];
  if (cited.size === 0) return all.length ? [{ label: NONE_CITED_LABEL, citations: all }] : [];
  const groups = [
    { label: CITED_LABEL, citations: all.filter((c) => cited.has(c.document.toLowerCase())) },
    { label: ALSO_LABEL, citations: all.filter((c) => !cited.has(c.document.toLowerCase())) },
  ];
  return groups.filter((g) => g.citations.length);
}

export const sourceKey = (c) => `${c.document}|${c.page}|${c.section}`;

/** Retrieved passages behind one citation (same document, page and section). */
export function chunksFor(citation, chunks) {
  return chunks.filter((k) => k.document === citation.document && k.page === citation.page && k.section === citation.section);
}

/**
 * Colour styles for documents. Static class names (Tailwind needs them written out in full) that point at the
 * --doc-1 ... --doc-6 tokens: palette accents and neutrals, never random colours.
 */
export const DOC_STYLES = [
  { dot: "bg-doc-1", ring: "ring-doc-1/60", open: "bg-doc-1/20" },
  { dot: "bg-doc-2", ring: "ring-doc-2/60", open: "bg-doc-2/20" },
  { dot: "bg-doc-3", ring: "ring-doc-3/60", open: "bg-doc-3/20" },
  { dot: "bg-doc-4", ring: "ring-doc-4/60", open: "bg-doc-4/20" },
  { dot: "bg-doc-5", ring: "ring-doc-5/60", open: "bg-doc-5/20" },
  { dot: "bg-doc-6", ring: "ring-doc-6/60", open: "bg-doc-6/20" },
];

/** One style per document, in order of first appearance, so two documents in one answer never share a colour (up to six). */
export function documentStyles(groups) {
  const styles = new Map();
  for (const group of groups) {
    for (const c of group.citations) {
      if (!styles.has(c.document)) styles.set(c.document, DOC_STYLES[styles.size % DOC_STYLES.length]);
    }
  }
  return styles;
}

/** The cited documents with their version and sorted page numbers, for the source trail. */
export function trailFor(groups) {
  const cited = groups.find((g) => g.label === CITED_LABEL);
  if (!cited) return [];
  const byDocument = new Map();
  for (const c of cited.citations) {
    const entry = byDocument.get(c.document) || { document: c.document, version: c.version || null, pages: [] };
    if (!entry.pages.includes(c.page)) entry.pages.push(c.page);
    byDocument.set(c.document, entry);
  }
  return [...byDocument.values()].map((e) => ({ ...e, pages: e.pages.sort((a, b) => a - b) }));
}
