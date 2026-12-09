import { useEffect, useState } from "react";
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
    <section aria-label={`Changes in ${docId}`} className="mt-6 rounded-2xl border border-slate-200 bg-white p-5">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="text-base font-semibold text-slate-900">Changes in “{docId}”</h2>
          {data && (
            <p className="text-sm text-slate-600">
              Version {data.from_version ?? "?"} → {data.to_version ?? "?"}
            </p>
          )}
        </div>
        <Button variant="secondary" onClick={onClose}>Close</Button>
      </div>
      <div className="mt-4">
        {loading && <p className="flex items-center gap-2 text-sm text-slate-600"><Spinner className="h-4 w-4" /> Comparing versions…</p>}
        {error && <ErrorMessage error={error} />}
        {data && data.changes.length === 0 && (
          <p className="text-sm text-slate-600">No section differences were found between these two versions.</p>
        )}
        {data && data.changes.length > 0 && (
          <ul className="divide-y divide-slate-100">
            {data.changes.map((c) => (
              <li key={c.section} className="flex items-center justify-between py-2 text-sm">
                <span className="text-slate-800">{c.section}</span>
                <StatusBadge status={c.change} />
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
