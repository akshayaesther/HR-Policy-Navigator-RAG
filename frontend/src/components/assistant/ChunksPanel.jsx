/** Expandable list of the text passages retrieval found, with scores. Graph-added passages are marked. */
export default function ChunksPanel({ chunks, linkedIds }) {
  if (!chunks.length) return null;
  return (
    <details className="mt-4 glass rounded-card">
      <summary className="cursor-pointer select-none px-4 py-3 text-sm font-semibold text-ink">
        Retrieved chunks ({chunks.length})
      </summary>
      <div className="border-t border-line px-4 py-3">
        <p className="text-xs text-muted">
          Scores are only comparable within one search mode (rerank scores are raw logits and can be negative).
        </p>
        <ol className="mt-3 space-y-3">
          {chunks.map((c) => (
            <li key={c.chunk_id} className="rounded-control border border-line bg-surface p-3.5 text-sm">
              <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted">
                <span className="font-semibold text-ink">#{c.rank} {c.document}</span>
                <span>page {c.page}</span>
                {c.version && <span>v{c.version}</span>}
                <span>{c.section}</span>
                <span className="ml-auto font-mono tabular-nums">score {c.score.toFixed(3)}</span>
                {linkedIds.has(c.chunk_id) && (
                  <span className="rounded bg-accent-soft px-1.5 py-0.5 font-semibold text-accent-text">added via link</span>
                )}
              </p>
              <p className="mt-2 whitespace-pre-line text-ink">{c.content}</p>
            </li>
          ))}
        </ol>
      </div>
    </details>
  );
}
