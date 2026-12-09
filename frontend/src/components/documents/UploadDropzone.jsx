import { useRef, useState } from "react";
import Button from "../ui/Button.jsx";

const ACCEPTED = [".pdf", ".md"];

function isAccepted(file) {
  return ACCEPTED.some((ext) => file.name.toLowerCase().endsWith(ext));
}

/** Drag-and-drop area (also a keyboard-usable button) that hands accepted files to `onFiles`. */
export default function UploadDropzone({ onFiles, disabled = false }) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [rejected, setRejected] = useState([]);

  function handle(fileList) {
    const files = Array.from(fileList);
    setRejected(files.filter((f) => !isAccepted(f)).map((f) => f.name));
    const accepted = files.filter(isAccepted);
    if (accepted.length) onFiles(accepted);
  }

  return (
    <div>
      <div
        onDragOver={(e) => { e.preventDefault(); if (!disabled) setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => { e.preventDefault(); setDragging(false); if (!disabled) handle(e.dataTransfer.files); }}
        className={`glass rounded-panel border-2 border-dashed px-6 py-10 text-center transition-all duration-300 sm:py-12 ${
          dragging ? "scale-[1.01] border-accent bg-accent-soft shadow-glow" : "border-line-strong"
        } ${disabled ? "opacity-70" : ""}`}
      >
        <span
          aria-hidden="true"
          className={`mx-auto inline-flex h-14 w-14 items-center justify-center rounded-full border transition-colors ${
            dragging ? "border-accent bg-accent-soft text-accent-text" : "border-line-strong text-primary"
          }`}
        >
          <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
            <path d="M12 16V4M7 9l5-5 5 5" />
            <path d="M5 16v3a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-3" />
          </svg>
        </span>
        <p className="mt-4 font-display text-xl font-semibold text-ink">Drag policy documents here</p>
        <p className="mt-1 text-sm text-muted">PDF or Markdown, up to 20 MB each</p>
        <Button variant="secondary" disabled={disabled} onClick={() => inputRef.current?.click()} className="mt-5">
          Choose files
        </Button>
        <input
          ref={inputRef}
          type="file"
          multiple
          accept=".pdf,.md"
          aria-label="Choose policy documents to upload"
          className="sr-only"
          onChange={(e) => { handle(e.target.files); e.target.value = ""; }}
        />
      </div>
      {rejected.length > 0 && (
        <p role="alert" className="mt-3 text-sm text-danger">
          Only .pdf and .md files are supported. Skipped: {rejected.join(", ")}
        </p>
      )}
    </div>
  );
}
