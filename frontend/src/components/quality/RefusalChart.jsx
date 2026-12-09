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
          <CartesianGrid stroke="var(--line)" strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="set" tick={{ fontSize: 12, fill: "var(--muted)" }} stroke="var(--line-strong)" />
          <YAxis domain={[0, 1]} tick={{ fontSize: 12, fill: "var(--muted)" }} stroke="var(--line-strong)" />
          <Tooltip contentStyle={{ background: "var(--surface-strong)", border: "1px solid var(--line-strong)", borderRadius: 12, color: "var(--ink)" }} cursor={{ fill: "var(--surface-hover)" }} />
          <Legend formatter={(name) => <span style={{ color: "var(--ink)" }}>{name}</span>} />
          <Bar dataKey="Refusal accuracy" fill="var(--chart-1)" radius={[4, 4, 0, 0]} label={{ position: "top", fontSize: 11, fill: "var(--ink)" }} />
          <Bar dataKey="Answer correctness" fill="var(--chart-2)" radius={[4, 4, 0, 0]} label={{ position: "top", fontSize: 11, fill: "var(--ink)" }} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
