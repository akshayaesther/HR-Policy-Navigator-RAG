/** Expandable list of the text passages retrieval found, with scores. Graph-added passages are marked. */
export default function ChunksPanel({ chunks, linkedIds }) {
  if (!chunks.length) return null;
  return (
    <details className="mt-4 rounded-xl border border-slate-200 bg-white">
      <summary className="cursor-pointer select-none px-4 py-2.5 text-sm font-medium text-slate-800">
        Retrieved chunks ({chunks.length})
      </summary>
      <div className="border-t border-slate-100 px-4 py-3">
        <p className="text-xs text-slate-500">
          Scores are only comparable within one search mode (rerank scores are raw logits and can be negative).
        </p>
        <ol className="mt-3 space-y-3">
          {chunks.map((c) => (
            <li key={c.chunk_id} className="rounded-lg bg-slate-50 p-3 text-sm">
              <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-600">
                <span className="font-semibold text-slate-800">#{c.rank} {c.document}</span>
                <span>page {c.page}</span>
                {c.version && <span>v{c.version}</span>}
                <span>{c.section}</span>
                <span className="ml-auto font-mono tabular-nums">score {c.score.toFixed(3)}</span>
                {linkedIds.has(c.chunk_id) && (
                  <span className="rounded bg-brand-100 px-1.5 py-0.5 font-medium text-brand-700">added via link</span>
                )}
              </p>
              <p className="mt-2 whitespace-pre-line text-slate-700">{c.content}</p>
            </li>
          ))}
        </ol>
      </div>
    </details>
  );
}
