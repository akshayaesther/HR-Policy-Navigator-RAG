import { useEffect, useRef } from "react";
import Button from "./Button.jsx";

/** Modal "are you sure?" box built on the native <dialog>, which traps focus and closes with Esc. */
export default function ConfirmDialog({ open, title, children, confirmLabel = "Delete", busy = false, onConfirm, onCancel }) {
  const ref = useRef(null);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  return (
    <dialog
      ref={ref}
      onCancel={(event) => {
        event.preventDefault();
        if (!busy) onCancel();
      }}
      aria-labelledby="confirm-title"
      className="glass m-auto w-full max-w-md rounded-panel bg-surface-strong p-0 text-ink shadow-lift backdrop:bg-bg-deep/70 backdrop:backdrop-blur-sm"
    >
      <div className="p-6">
        <h2 id="confirm-title" className="text-xl font-semibold text-ink">{title}</h2>
        <div className="mt-2 text-sm text-muted">{children}</div>
        <div className="mt-6 flex justify-end gap-2">
          <Button variant="secondary" onClick={onCancel} disabled={busy}>Cancel</Button>
          <Button variant="danger" onClick={onConfirm} disabled={busy}>{busy ? "Deleting…" : confirmLabel}</Button>
        </div>
      </div>
    </dialog>
  );
}
