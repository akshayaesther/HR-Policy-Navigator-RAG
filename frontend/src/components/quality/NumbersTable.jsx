import { score } from "../../lib/format.js";

/** The exact saved numbers as a table (also the text alternative to the charts). */
export default function NumbersTable({ dataset }) {
  return (
    <div className="overflow-x-auto">
      <table className="min-w-full text-sm">
        <caption className="sr-only">{dataset.label}: retrieval results by mode</caption>
        <thead className="border-b border-line-strong text-left text-xs font-bold uppercase tracking-[0.1em] text-muted">
          <tr>
            <th scope="col" className="py-3 pr-4">Mode</th>
            <th scope="col" className="py-3 pr-4 text-right">Hit@5</th>
            <th scope="col" className="py-3 pr-4 text-right">MRR</th>
            <th scope="col" className="py-3 text-right">Refusal accuracy (gate only)</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {dataset.retrieval.map((r) => (
            <tr key={r.mode}>
              <th scope="row" className="py-3 pr-4 text-left font-semibold text-ink">{r.mode}</th>
              <td className="py-3 pr-4 text-right tabular-nums text-ink">{score(r.hit_at_5)}</td>
              <td className="py-3 pr-4 text-right tabular-nums text-ink">{score(r.mrr)}</td>
              <td className="py-3 text-right tabular-nums text-ink">{score(r.gate_refusal_accuracy)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
