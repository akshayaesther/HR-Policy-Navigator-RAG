import { useEffect, useRef, useState } from "react";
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
  "mt-1.5 w-full rounded-control border border-line-strong bg-bg/40 px-3.5 py-2.5 text-sm text-ink placeholder:text-muted transition-colors focus:border-accent";

/**
 * Question box with retrieval mode, "as of" date and Fast/Accurate switch. Ctrl+Enter submits.
 * `draft` ({ text, id }) fills the box when an example question is chosen; it never sends anything by itself.
 */
export default function QuestionForm({ onSubmit, disabled, draft }) {
  const [query, setQuery] = useState("");
  const textarea = useRef(null);
  useEffect(() => {
    if (!draft) return;
    setQuery(draft.text);
    textarea.current?.focus();
  }, [draft]);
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
    <form onSubmit={submit} className="glass rounded-panel p-5 shadow-lift sm:p-6">
      <label htmlFor="question" className="text-sm font-semibold text-ink">Your question</label>
      <textarea
        id="question"
        ref={textarea}
        rows={3}
        maxLength={4000}
        value={query}
        disabled={disabled}
        placeholder="e.g. How many paid annual leave days do full-time employees get?"
        onChange={(e) => setQuery(e.target.value)}
        onKeyDown={(e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) submit(e); }}
        className={`${fieldClass} resize-y disabled:opacity-60`}
      />
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <div>
          <label htmlFor="mode" className="text-sm font-semibold text-ink">Search mode</label>
          <select id="mode" value={mode} onChange={(e) => setMode(e.target.value)} disabled={disabled} className={fieldClass}>
            {MODES.map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="as-of" className="text-sm font-semibold text-ink">As of date (optional)</label>
          <input id="as-of" type="date" value={asOf} onChange={(e) => setAsOf(e.target.value)} disabled={disabled} className={fieldClass} />
          <p className="mt-1 text-xs text-muted">Uses the policy versions in force on that date.</p>
        </div>
      </div>
      <fieldset className="mt-3" disabled={disabled}>
        <legend className="text-sm font-semibold text-ink">Answer quality</legend>
        <div className="mt-1 grid gap-2 sm:grid-cols-2">
          {SPEEDS.map((s) => (
            <label
              key={s.value}
              className={`flex cursor-pointer items-start gap-3 rounded-control border p-3 text-sm transition-colors has-[:focus-visible]:outline has-[:focus-visible]:outline-[3px] has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-[var(--focus)] ${
                speed === s.value ? "border-accent bg-accent-soft" : "border-line-strong hover:bg-surface-hover"
              }`}
            >
              <input type="radio" name="speed" value={s.value} checked={speed === s.value} onChange={() => setSpeed(s.value)} className="mt-1 accent-primary-fill" />
              <span><span className="font-semibold text-ink">{s.label}</span><br /><span className="text-xs text-muted">{s.hint}</span></span>
            </label>
          ))}
        </div>
      </fieldset>
      <div className="mt-4 flex items-center justify-between gap-3">
        <span className="text-xs text-muted">Ctrl+Enter to send</span>
        <Button type="submit" variant="accent" className="px-6" disabled={disabled || !query.trim()}>Ask</Button>
      </div>
    </form>
  );
}
