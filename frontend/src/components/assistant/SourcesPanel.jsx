import { useId, useState } from "react";
import { citationLabel } from "../../lib/answer.js";
import { chunksFor, documentStyles, sourceKey } from "../../lib/sources.js";

/**
 * Labelled groups of source chips. Each chip is a real button (keyboard and touch friendly); activating
 * one shows its passage in a panel below the groups, so nothing ever covers a neighbouring chip.
 * Chips are coloured per document. `tone="neutral"` (used for refusals) drops the colours, because
 * those sources are only related material and never support an answer.
 */
export default function SourcesPanel({ groups, chunks, tone = "colour" }) {
  const [openKey, setOpenKey] = useState(null);
  const panelId = useId();
  const all = groups.flatMap((g) => g.citations);
  const selected = all.find((c) => sourceKey(c) === openKey) || null;
  const styles = documentStyles(groups);
  if (!all.length) return null;

  return (
    <div className="mt-5" onKeyDown={(e) => { if (e.key === "Escape") setOpenKey(null); }}>
      {groups.map((group) => (
        <div key={group.label} className="mt-4 first:mt-0" role="group" aria-label={group.label}>
          <p className="text-xs font-bold uppercase tracking-[0.12em] text-muted">{group.label}</p>
          <ul className="mt-2 flex flex-wrap gap-2">
            {group.citations.map((c) => {
              const key = sourceKey(c);
              const open = key === openKey;
              const style = tone === "colour" ? styles.get(c.document) : null;
              return (
                <li key={key}>
                  <button
                    type="button"
                    aria-expanded={open}
                    aria-controls={panelId}
                    onClick={() => setOpenKey(open ? null : key)}
                    className={`inline-flex items-center gap-2 rounded-full px-3.5 py-1.5 text-xs font-semibold text-ink ring-1 ring-inset transition-all duration-200 hover:-translate-y-0.5 ${
                      style ? style.ring : "ring-line-strong"
                    } ${open ? (style ? style.open : "bg-surface-hover") : "bg-surface hover:bg-surface-hover"}`}
                  >
                    <span aria-hidden="true" className={`h-2.5 w-2.5 shrink-0 rounded-full ${style ? style.dot : "border border-muted"}`} />
                    {citationLabel(c)}
                  </button>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
      <div id={panelId} role="region" aria-live="polite" aria-label="Source text">
        {selected && (
          <div className="mt-4 rounded-card border border-line bg-surface p-4 text-sm">
            <div className="flex items-start justify-between gap-3">
              <p className="text-xs font-semibold text-ink">
                {selected.document}, page {selected.page}
                {selected.version ? `, version ${selected.version}` : ""} · {selected.section}
              </p>
              <button type="button" onClick={() => setOpenKey(null)} className="text-xs font-semibold text-primary hover:underline">
                Close
              </button>
            </div>
            {chunksFor(selected, chunks).length === 0 ? (
              <p className="mt-2 text-muted">No passage text is available for this source.</p>
            ) : (
              chunksFor(selected, chunks).map((k) => (
                <p key={k.chunk_id} className="mt-2 whitespace-pre-line text-ink">{k.content}</p>
              ))
            )}
          </div>
        )}
      </div>
    </div>
  );
}
