import { citationLabel } from "../../lib/answer.js";

/** One chip per cited place: document, page and version. */
export default function CitationChips({ citations, label }) {
  if (!citations.length) return null;
  return (
    <div className="mt-4">
      <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p>
      <ul className="mt-2 flex flex-wrap gap-2">
        {citations.map((c) => (
          <li
            key={`${c.document}-${c.page}-${c.section}`}
            title={c.section}
            className="rounded-full bg-white px-3 py-1 text-xs font-medium text-slate-700 ring-1 ring-inset ring-slate-300"
          >
            {citationLabel(c)}
          </li>
        ))}
      </ul>
    </div>
  );
}
