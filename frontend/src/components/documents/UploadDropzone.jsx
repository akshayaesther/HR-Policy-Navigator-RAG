import { useRef, useState } from "react";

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
        className={`rounded-2xl border-2 border-dashed p-8 text-center transition-colors ${
          dragging ? "border-brand-600 bg-brand-50" : "border-slate-300 bg-white"
        }`}
      >
        <p className="text-sm font-medium text-slate-800">Drag policy documents here</p>
        <p className="mt-1 text-xs text-slate-500">PDF or Markdown, up to 20 MB each</p>
        <button
          type="button"
          disabled={disabled}
          onClick={() => inputRef.current?.click()}
          className="mt-4 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:text-slate-400"
        >
          Choose files
        </button>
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
        <p role="alert" className="mt-2 text-sm text-red-700">
          Only .pdf and .md files are supported. Skipped: {rejected.join(", ")}
        </p>
      )}
    </div>
  );
}
