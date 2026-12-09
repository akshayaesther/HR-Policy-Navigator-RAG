import { documentStyles, trailFor } from "../../lib/sources.js";

/**
 * "Source trail": a line from the answer to each document it cited, with the pages used.
 * Only validated citations appear here, so an answer that cited nothing valid shows no trail.
 */
export default function SourceTrail({ groups }) {
  const trail = trailFor(groups);
  if (!trail.length) return null;
  const styles = documentStyles(groups);
  return (
    <section aria-label="Source trail" className="mt-6">
      <p className="text-xs font-bold uppercase tracking-[0.12em] text-muted">Source trail</p>
      <ol className="relative mt-3 ml-1.5 space-y-3 border-l-2 border-dashed border-line-strong pl-6">
        <li className="relative text-sm font-semibold text-ink">
          <span aria-hidden="true" className="absolute -left-[31px] top-1 h-3 w-3 rounded-full bg-accent ring-4 ring-bg" />
          Answer
        </li>
        {trail.map((entry) => (
          <li key={entry.document} className="relative text-sm text-ink">
            <span aria-hidden="true" className={`absolute -left-[31px] top-1 h-3 w-3 rounded-full ring-4 ring-bg ${styles.get(entry.document)?.dot}`} />
            <span className="font-semibold">{entry.document}</span>
            {entry.version && <span className="text-muted"> · version {entry.version}</span>}
            <span className="ml-2 inline-flex flex-wrap gap-1.5 align-middle">
              {entry.pages.map((page) => (
                <span key={page} className="rounded-md bg-accent-soft px-2 py-0.5 text-xs font-semibold text-accent-text">
                  page {page}
                </span>
              ))}
            </span>
          </li>
        ))}
      </ol>
    </section>
  );
}
