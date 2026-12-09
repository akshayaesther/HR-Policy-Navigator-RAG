/** Cross-document links the policy graph used to add context for this question. */
export default function LinksPanel({ links }) {
  if (!links.length) return null;
  return (
    <details className="mt-3 rounded-xl border border-slate-200 bg-white">
      <summary className="cursor-pointer select-none px-4 py-2.5 text-sm font-medium text-slate-800">
        Linked policies ({links.length})
      </summary>
      <ul className="space-y-2 border-t border-slate-100 px-4 py-3 text-sm text-slate-700">
        {links.map((l) => (
          <li key={`${l.source_chunk_id}-${l.target_chunk_id}`}>
            <span className="font-medium">{l.source_document}</span>
            <span className="mx-2 text-slate-400" aria-hidden="true">→</span>
            <span className="sr-only"> links to </span>
            <span className="font-medium">{l.target_document}</span>
            <span className="ml-2 rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-600">{l.relation}</span>
          </li>
        ))}
      </ul>
    </details>
  );
}
