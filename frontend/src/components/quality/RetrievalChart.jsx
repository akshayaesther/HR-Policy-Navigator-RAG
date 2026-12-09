import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

const MODE_LABELS = { "dense-only": "Dense", "BM25-only": "BM25", hybrid: "Hybrid", "hybrid+rerank": "Hybrid + rerank" };

/** Bar chart of Hit@5 and MRR for the four retrieval modes. Values are the saved numbers, unrounded. */
export default function RetrievalChart({ rows, title }) {
  const data = rows.map((r) => ({ mode: MODE_LABELS[r.mode] || r.mode, "Hit@5": r.hit_at_5, MRR: r.mrr }));
  return (
    <figure aria-label={title}>
      <div className="h-72" role="img" aria-label={`${title}: ${data.map((d) => `${d.mode} Hit@5 ${d["Hit@5"]}, MRR ${d.MRR}`).join("; ")}`}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 16, right: 8, left: -8, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis dataKey="mode" tick={{ fontSize: 12 }} />
            <YAxis domain={[0, 1]} tick={{ fontSize: 12 }} />
            <Tooltip />
            <Legend />
            <Bar dataKey="Hit@5" fill="#4f46e5" radius={[4, 4, 0, 0]} label={{ position: "top", fontSize: 11 }} />
            <Bar dataKey="MRR" fill="#0d9488" radius={[4, 4, 0, 0]} label={{ position: "top", fontSize: 11 }} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </figure>
  );
}
