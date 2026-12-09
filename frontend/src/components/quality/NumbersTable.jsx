import { score } from "../../lib/format.js";

/** The exact saved numbers as a table (also the text alternative to the charts). */
export default function NumbersTable({ dataset }) {
  return (
    <div className="overflow-x-auto">
      <table className="min-w-full text-sm">
        <caption className="sr-only">{dataset.label}: retrieval results by mode</caption>
        <thead className="text-left text-xs uppercase tracking-wide text-slate-500">
          <tr>
            <th scope="col" className="py-2 pr-4">Mode</th>
            <th scope="col" className="py-2 pr-4 text-right">Hit@5</th>
            <th scope="col" className="py-2 pr-4 text-right">MRR</th>
            <th scope="col" className="py-2 text-right">Refusal accuracy (gate only)</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {dataset.retrieval.map((r) => (
            <tr key={r.mode}>
              <th scope="row" className="py-2 pr-4 text-left font-medium text-slate-800">{r.mode}</th>
              <td className="py-2 pr-4 text-right tabular-nums">{score(r.hit_at_5)}</td>
              <td className="py-2 pr-4 text-right tabular-nums">{score(r.mrr)}</td>
              <td className="py-2 text-right tabular-nums">{score(r.gate_refusal_accuracy)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
