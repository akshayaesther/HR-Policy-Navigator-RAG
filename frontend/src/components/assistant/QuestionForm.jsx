import { useState } from "react";
import Button from "../ui/Button.jsx";

export const MODES = [
  { value: "hybrid_rerank", label: "Hybrid + rerank (best)" },
  { value: "hybrid", label: "Hybrid" },
  { value: "bm25", label: "Keyword (BM25)" },
  { value: "dense", label: "Dense (embeddings)" },
];

const SPEEDS = [
  { value: "accurate", label: "Accurate", hint: "qwen2.5 7B, about 1–2 minutes" },
  { value: "fast", label: "Fast", hint: "qwen2.5 3B, under a minute, a little less accurate" },
];

const fieldClass =
  "mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm";

/** Question box with retrieval mode, "as of" date and Fast/Accurate switch. Ctrl+Enter submits. */
export default function QuestionForm({ onSubmit, disabled }) {
  const [query, setQuery] = useState("");
  const [mode, setMode] = useState("hybrid_rerank");
  const [asOf, setAsOf] = useState("");
  const [speed, setSpeed] = useState("accurate");

  function submit(event) {
    event?.preventDefault();
    const text = query.trim();
    if (!text || disabled) return;
    onSubmit({
      query: text,
      mode,
      model_choice: speed,
      ...(asOf ? { as_of_date: asOf } : {}),
    });
    setQuery("");
  }

  return (
    <form onSubmit={submit} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
      <label htmlFor="question" className="text-sm font-medium text-slate-800">Your question</label>
      <textarea
        id="question"
        rows={3}
        maxLength={4000}
        value={query}
        disabled={disabled}
        placeholder="e.g. How many paid annual leave days do full-time employees get?"
        onChange={(e) => setQuery(e.target.value)}
        onKeyDown={(e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) submit(e); }}
        className={`${fieldClass} resize-y disabled:bg-slate-50`}
      />
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <div>
          <label htmlFor="mode" className="text-sm font-medium text-slate-800">Search mode</label>
          <select id="mode" value={mode} onChange={(e) => setMode(e.target.value)} disabled={disabled} className={fieldClass}>
            {MODES.map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="as-of" className="text-sm font-medium text-slate-800">As of date (optional)</label>
          <input id="as-of" type="date" value={asOf} onChange={(e) => setAsOf(e.target.value)} disabled={disabled} className={fieldClass} />
          <p className="mt-1 text-xs text-slate-500">Uses the policy versions in force on that date.</p>
        </div>
      </div>
      <fieldset className="mt-3" disabled={disabled}>
        <legend className="text-sm font-medium text-slate-800">Answer quality</legend>
        <div className="mt-1 grid gap-2 sm:grid-cols-2">
          {SPEEDS.map((s) => (
            <label
              key={s.value}
              className={`flex cursor-pointer items-start gap-2 rounded-lg border p-2.5 text-sm has-[:focus-visible]:outline has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-brand-600 ${
                speed === s.value ? "border-brand-600 bg-brand-50" : "border-slate-300"
              }`}
            >
              <input type="radio" name="speed" value={s.value} checked={speed === s.value} onChange={() => setSpeed(s.value)} className="mt-1" />
              <span><span className="font-medium text-slate-900">{s.label}</span><br /><span className="text-xs text-slate-600">{s.hint}</span></span>
            </label>
          ))}
        </div>
      </fieldset>
      <div className="mt-4 flex items-center justify-between gap-3">
        <span className="text-xs text-slate-500">Ctrl+Enter to send</span>
        <Button type="submit" disabled={disabled || !query.trim()}>Ask</Button>
      </div>
    </form>
  );
}
