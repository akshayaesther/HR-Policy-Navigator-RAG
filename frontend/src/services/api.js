// All backend calls live here. Components never call fetch() themselves.
const BASE_URL = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

export const API_URL = BASE_URL;

/** Error thrown for every failed call. `offline` is true when the server could not be reached at all. */
export class ApiError extends Error {
  constructor(message, { status = null, offline = false } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.offline = offline;
  }
}

function detailText(detail) {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((d) => d.msg || JSON.stringify(d)).join("; ");
  return null;
}

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(`${BASE_URL}${path}`, options);
  } catch (error) {
    if (error?.name === "AbortError") throw error; // a user cancel is not a failure
    throw new ApiError(`Cannot reach the backend at ${BASE_URL}.`, { offline: true });
  }
  if (!response.ok) {
    let detail = null;
    try {
      detail = detailText((await response.json()).detail);
    } catch {
      /* response had no JSON body */
    }
    throw new ApiError(detail || `The server answered with HTTP ${response.status}.`, {
      status: response.status,
    });
  }
  if (response.status === 204) return null;
  return response.json();
}

export const getHealth = () => request("/health");
export const getMetrics = () => request("/metrics");
export const listDocuments = () => request("/documents");
export const getChanges = (docId) => request(`/documents/${encodeURIComponent(docId)}/changes`);
export const deleteDocument = (id) => request(`/documents/${encodeURIComponent(id)}`, { method: "DELETE" });

export function uploadDocument(file) {
  const body = new FormData();
  body.append("file", file);
  return request("/documents/upload", { method: "POST", body });
}

/**
 * Ask a question. `body` = { query, mode, as_of_date?, model_choice? }.
 * Pass an AbortSignal to let the user cancel (the request can take minutes on CPU).
 */
export function askQuestion(body, signal) {
  return request("/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
}

export const getQuality = () => request("/quality");
