import Spinner from "../ui/Spinner.jsx";

const LABELS = {
  uploading: "Uploading and indexing… (scanned PDFs can take a while)",
  done: "Added",
  skipped: "Already uploaded (identical file), nothing changed",
  error: "Failed",
};

/** One line per file from the current upload batch, with its outcome. */
export default function UploadList({ items, onDismiss }) {
  if (!items.length) return null;
  return (
    <section aria-label="Upload progress" className="glass mt-4 rounded-card p-5">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold text-ink">Uploads</h2>
        <button type="button" onClick={onDismiss} className="text-xs font-semibold text-primary hover:underline">
          Clear
        </button>
      </div>
      <ul className="mt-2 space-y-2" aria-live="polite">
        {items.map((item) => (
          <li key={item.id} className="flex items-start gap-2 text-sm">
            {item.state === "uploading" && <Spinner className="mt-0.5 h-4 w-4" />}
            <span className="font-semibold text-ink">{item.name}</span>
            <span className={item.state === "error" ? "text-danger" : item.state === "done" ? "text-success" : "text-muted"}>
              {item.state === "error" ? `${LABELS.error}: ${item.message}` : LABELS[item.state]}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
