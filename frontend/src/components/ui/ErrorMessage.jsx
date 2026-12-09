import { API_URL } from "../../services/api.js";

const START_COMMANDS = `.\\.venv\\Scripts\\Activate.ps1
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000`;

/** Shows a failed call. When the backend is unreachable it explains how to start it. */
export default function ErrorMessage({ error, onRetry }) {
  if (!error) return null;
  return (
    <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900">
      <p className="font-semibold">
        {error.offline ? "The backend is not running" : "Something went wrong"}
      </p>
      <p className="mt-1">{error.message}</p>
      {error.offline && (
        <div className="mt-3">
          <p>
            Start it from the project folder in PowerShell, then try again (the frontend expects it at{" "}
            <code className="rounded bg-white px-1">{API_URL}</code>):
          </p>
          <pre className="mt-2 overflow-x-auto rounded-lg bg-slate-900 p-3 text-xs text-slate-100">{START_COMMANDS}</pre>
        </div>
      )}
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-3 rounded-lg border border-red-300 bg-white px-3 py-1.5 font-medium text-red-800 hover:bg-red-100"
        >
          Try again
        </button>
      )}
    </div>
  );
}
