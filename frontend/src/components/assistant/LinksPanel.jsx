/** Cross-document links the policy graph used to add context for this question. */
export default function LinksPanel({ links }) {
  if (!links.length) return null;
  return (
    <details className="mt-3 glass rounded-card">
      <summary className="cursor-pointer select-none px-4 py-3 text-sm font-semibold text-ink">
        Linked policies ({links.length})
      </summary>
      <ul className="space-y-2 border-t border-line px-4 py-3 text-sm text-ink">
        {links.map((l) => (
          <li key={`${l.source_chunk_id}-${l.target_chunk_id}`}>
            <span className="font-medium">{l.source_document}</span>
            <span className="mx-2 text-muted" aria-hidden="true">→</span>
            <span className="sr-only"> links to </span>
            <span className="font-medium">{l.target_document}</span>
            <span className="ml-2 rounded bg-surface-hover px-1.5 py-0.5 text-xs text-muted">{l.relation}</span>
          </li>
        ))}
      </ul>
    </details>
  );
}
