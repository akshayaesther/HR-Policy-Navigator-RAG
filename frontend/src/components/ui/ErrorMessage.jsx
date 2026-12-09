import { API_URL } from "../../services/api.js";

const START_COMMANDS = `.\\.venv\\Scripts\\Activate.ps1
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000`;

/** Shows a failed call. When the backend is unreachable it explains how to start it. */
export default function ErrorMessage({ error, onRetry }) {
  if (!error) return null;
  return (
    <div role="alert" className="rounded-card border border-danger/50 bg-danger-soft p-5 text-sm text-ink backdrop-blur">
      <p className="font-semibold text-danger">
        {error.offline ? "The backend is not running" : "Something went wrong"}
      </p>
      <p className="mt-1">{error.message}</p>
      {error.offline && (
        <div className="mt-3">
          <p>
            Start it from the project folder in PowerShell, then try again (the frontend expects it at{" "}
            <code className="rounded bg-surface-strong px-1.5 py-0.5">{API_URL}</code>):
          </p>
          <pre className="mt-2 overflow-x-auto rounded-control border border-line bg-bg-deep p-3 text-xs text-ink">{START_COMMANDS}</pre>
        </div>
      )}
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-3 rounded-control border border-danger/60 bg-surface px-3.5 py-2 font-semibold text-danger hover:bg-surface-hover"
        >
          Try again
        </button>
      )}
    </div>
  );
}
