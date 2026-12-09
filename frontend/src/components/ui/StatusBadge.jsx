const STYLES = {
  active: "bg-success-soft text-success ring-success/40",
  superseded: "bg-surface-hover text-muted ring-line-strong",
  added: "bg-success-soft text-success ring-success/40",
  removed: "bg-danger-soft text-danger ring-danger/40",
  changed: "bg-accent-soft text-accent-text ring-accent/50",
};

/** Coloured pill. Text always states the status, so colour is never the only signal. */
export default function StatusBadge({ status }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold capitalize ring-1 ring-inset ${STYLES[status] || STYLES.superseded}`}
    >
      <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-current" />
      {status}
    </span>
  );
}
