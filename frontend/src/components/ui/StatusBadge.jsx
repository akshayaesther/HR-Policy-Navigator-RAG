const STYLES = {
  active: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  superseded: "bg-slate-100 text-slate-600 ring-slate-500/20",
  added: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  removed: "bg-red-50 text-red-700 ring-red-600/20",
  changed: "bg-amber-50 text-amber-800 ring-amber-600/20",
};

/** Coloured pill. Text always states the status, so colour is never the only signal. */
export default function StatusBadge({ status }) {
  return (
    <span
      className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ring-1 ring-inset ${STYLES[status] || STYLES.superseded}`}
    >
      {status}
    </span>
  );
}
