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
    <section aria-label="Upload progress" className="mt-4 rounded-xl border border-slate-200 bg-white p-4">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold text-slate-800">Uploads</h2>
        <button type="button" onClick={onDismiss} className="text-xs font-medium text-brand-700 hover:underline">
          Clear
        </button>
      </div>
      <ul className="mt-2 space-y-2" aria-live="polite">
        {items.map((item) => (
          <li key={item.id} className="flex items-start gap-2 text-sm">
            {item.state === "uploading" && <Spinner className="mt-0.5 h-4 w-4" />}
            <span className="font-medium text-slate-800">{item.name}</span>
            <span className={item.state === "error" ? "text-red-700" : "text-slate-600"}>
              {item.state === "error" ? `${LABELS.error}: ${item.message}` : LABELS[item.state]}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
