import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { getChanges } from "../../services/api.js";
import Button from "../ui/Button.jsx";
import ErrorMessage from "../ui/ErrorMessage.jsx";
import Spinner from "../ui/Spinner.jsx";
import StatusBadge from "../ui/StatusBadge.jsx";

/** Section-level differences between the two latest versions of one policy family. */
export default function ChangesPanel({ docId, onClose }) {
  const [state, setState] = useState({ loading: true, data: null, error: null });

  useEffect(() => {
    let cancelled = false;
    setState({ loading: true, data: null, error: null });
    getChanges(docId)
      .then((data) => !cancelled && setState({ loading: false, data, error: null }))
      .catch((error) => !cancelled && setState({ loading: false, data: null, error }));
    return () => { cancelled = true; };
  }, [docId]);

  const { loading, data, error } = state;
  return (
    <motion.section
      aria-label={`Changes in ${docId}`}
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
      className="glass relative mt-6 overflow-hidden rounded-panel p-6 shadow-lift"
    >
      <span aria-hidden="true" className="absolute inset-y-0 left-0 w-1.5 bg-gradient-to-b from-accent to-primary-fill" />
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="text-xl font-semibold text-ink">Changes in “{docId}”</h2>
          {data && (
            <p className="mt-1 text-sm text-muted">
              Version{" "}
              <span className="rounded-md bg-surface-hover px-2 py-0.5 font-semibold text-ink">{data.from_version ?? "?"}</span>
              <span aria-hidden="true" className="mx-1.5 text-accent-text">→</span>
              <span className="sr-only"> to </span>
              <span className="rounded-md bg-accent-soft px-2 py-0.5 font-semibold text-accent-text">{data.to_version ?? "?"}</span>
            </p>
          )}
        </div>
        <Button variant="secondary" onClick={onClose}>Close</Button>
      </div>
      <div className="mt-4">
        {loading && <p className="flex items-center gap-2 text-sm text-muted"><Spinner className="h-4 w-4" /> Comparing versions…</p>}
        {error && <ErrorMessage error={error} />}
        {data && data.changes.length === 0 && (
          <p className="text-sm text-muted">No section differences were found between these two versions.</p>
        )}
        {data && data.changes.length > 0 && (
          <ul className="divide-y divide-line">
            {data.changes.map((c) => (
              <li key={c.section} className="flex items-center justify-between gap-3 py-3 text-sm">
                <span className="text-ink">{c.section}</span>
                <StatusBadge status={c.change} />
              </li>
            ))}
          </ul>
        )}
      </div>
    </motion.section>
  );
}
