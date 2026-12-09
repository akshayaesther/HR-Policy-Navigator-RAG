import { formatLatency } from "../../lib/answer.js";

/** Small line under each result: latency, search mode and model. */
export default function ResultMeta({ result }) {
  return (
    <p className="mt-4 text-xs text-slate-500">
      Answered in <strong className="font-semibold text-slate-700">{formatLatency(result.latency_ms)}</strong>
      {" · "}mode {result.mode}
      {result.model ? ` · model ${result.model}` : " · no model call (refused before generation)"}
    </p>
  );
}
