export const REFUSAL_TEXT = "I cannot answer based on internal documentation.";
const FOOTER_MARKER = "Policy version(s) used:";

/** Split an answer into its body and the "Policy version(s) used" footer the backend appends. */
export function splitAnswer(answer) {
  const index = answer.indexOf(FOOTER_MARKER);
  if (index === -1) return { body: answer.trim(), footer: null };
  return { body: answer.slice(0, index).trim(), footer: answer.slice(index).trim() };
}

/** "mm:ss" for the waiting counter. */
export function formatElapsed(totalSeconds) {
  const m = Math.floor(totalSeconds / 60);
  const s = totalSeconds % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

/** Human latency: "850 ms" below a second, otherwise "93.4 s". */
export function formatLatency(ms) {
  return ms < 1000 ? `${Math.round(ms)} ms` : `${(ms / 1000).toFixed(1)} s`;
}

/** Citation chip text: document, page and version (version only when the document has one). */
export function citationLabel(c) {
  return `${c.document} · p. ${c.page}${c.version ? ` · v${c.version}` : ""}`;
}
