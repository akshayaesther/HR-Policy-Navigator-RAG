import useElapsedSeconds from "../../hooks/useElapsedSeconds.js";
import { formatElapsed } from "../../lib/answer.js";
import Button from "../ui/Button.jsx";
import Spinner from "../ui/Spinner.jsx";

/** Shown while the backend works. Honest about the wait: no fake progress bar. */
export default function PendingCard({ question, fast, onCancel }) {
  const seconds = useElapsedSeconds(true);
  return (
    <div role="status" aria-live="polite" className="rounded-2xl border border-brand-100 bg-brand-50 p-5">
      <div className="flex items-center gap-3">
        <Spinner className="h-5 w-5" />
        <p className="font-medium text-slate-900">Reading policy documents…</p>
        <span className="ml-auto font-mono text-sm tabular-nums text-slate-700" aria-label="Elapsed time">{formatElapsed(seconds)}</span>
      </div>
      <p className="mt-2 text-sm text-slate-600">
        This laptop runs the model on the CPU, so {fast ? "a Fast answer can take up to a minute" : "an Accurate answer usually takes 1 to 2 minutes"}.
        Questions the documents cannot answer are refused within a few seconds.
      </p>
      <p className="mt-2 truncate text-sm text-slate-500">“{question}”</p>
      <div className="mt-3">
        <Button variant="secondary" onClick={onCancel}>Cancel</Button>
      </div>
    </div>
  );
}
