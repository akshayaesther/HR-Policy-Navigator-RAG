import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

/** Refusal accuracy (and answer correctness) per question set, from the full-pipeline runs. */
export default function RefusalChart({ datasets }) {
  const data = datasets
    .filter((d) => d.full_pipeline)
    .map((d) => ({
      set: d.label,
      "Refusal accuracy": d.full_pipeline.refusal_accuracy,
      "Answer correctness": d.full_pipeline.answer_correctness,
    }));
  if (!data.length) return null;
  return (
    <div className="h-72" role="img" aria-label={`Refusal accuracy and answer correctness: ${data.map((d) => `${d.set} ${d["Refusal accuracy"]} and ${d["Answer correctness"]}`).join("; ")}`}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 16, right: 8, left: -8, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="set" tick={{ fontSize: 12 }} />
          <YAxis domain={[0, 1]} tick={{ fontSize: 12 }} />
          <Tooltip />
          <Legend />
          <Bar dataKey="Refusal accuracy" fill="#4f46e5" radius={[4, 4, 0, 0]} label={{ position: "top", fontSize: 11 }} />
          <Bar dataKey="Answer correctness" fill="#0d9488" radius={[4, 4, 0, 0]} label={{ position: "top", fontSize: 11 }} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
