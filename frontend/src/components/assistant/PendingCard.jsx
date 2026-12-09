import { motion } from "framer-motion";
import useElapsedSeconds from "../../hooks/useElapsedSeconds.js";
import { formatElapsed } from "../../lib/answer.js";
import CompassLogo from "../brand/CompassLogo.jsx";
import Button from "../ui/Button.jsx";

/** Shown while the backend works. Honest about the wait: the needle only shows activity, there is no progress bar. */
export default function PendingCard({ question, fast, onCancel }) {
  const seconds = useElapsedSeconds(true);
  return (
    <motion.div
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
      role="status"
      aria-live="polite"
      className="glass rounded-panel p-6"
    >
      <div className="flex items-center gap-4">
        <CompassLogo size={52} spinning decorative />
        <div className="min-w-0 flex-1">
          <p className="font-display text-xl font-semibold text-ink">Reading policy documents…</p>
          <p className="mt-0.5 truncate text-sm text-muted">“{question}”</p>
        </div>
        <span className="rounded-full bg-accent-soft px-3 py-1 font-mono text-sm font-semibold tabular-nums text-accent-text" aria-label="Elapsed time">
          {formatElapsed(seconds)}
        </span>
      </div>
      <p className="mt-4 text-sm text-muted">
        This laptop runs the model on the CPU, so {fast ? "a Fast answer can take up to a minute" : "an Accurate answer usually takes 1 to 2 minutes"}.
        Questions the documents cannot answer are refused within a few seconds.
      </p>
      <div className="mt-4">
        <Button variant="secondary" onClick={onCancel}>Cancel</Button>
      </div>
    </motion.div>
  );
}
