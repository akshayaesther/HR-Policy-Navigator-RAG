import AnswerCard from "./AnswerCard.jsx";
import ChunksPanel from "./ChunksPanel.jsx";
import LinksPanel from "./LinksPanel.jsx";
import PendingCard from "./PendingCard.jsx";
import RefusalCard from "./RefusalCard.jsx";
import ErrorMessage from "../ui/ErrorMessage.jsx";

const ERROR_HINTS = {
  504: "The model was still generating when the server's time limit ran out. Try again, or use Fast.",
  503: "Ollama is not reachable. Start Ollama on this computer, then ask again.",
  502: "Ollama sent back an unusable reply. Try again.",
};

/** One question and its current state: waiting, failed, cancelled or answered. */
export default function ConversationItem({ turn, onCancel }) {
  const { request, status, result, error } = turn;
  const linkedIds = new Set((result?.links_used || []).map((l) => l.target_chunk_id));
  return (
    <article className="space-y-3" aria-label={`Question: ${request.query}`}>
      <div className="flex justify-end">
        <p className="max-w-[88%] whitespace-pre-line rounded-card rounded-br-md bg-primary-fill px-5 py-3 text-sm font-medium text-on-primary shadow-glass">
          {request.query}
        </p>
      </div>
      {status === "pending" && <PendingCard question={request.query} fast={request.model_choice === "fast"} onCancel={onCancel} />}
      {status === "cancelled" && (
        <p className="rounded-card border border-line bg-surface p-4 text-sm text-ink">
          Cancelled. (The server may still finish the request in the background.)
        </p>
      )}
      {status === "error" && (
        <div>
          <ErrorMessage error={error} />
          {ERROR_HINTS[error.status] && <p className="mt-2 text-sm text-muted">{ERROR_HINTS[error.status]}</p>}
        </div>
      )}
      {status === "done" && (
        <>
          {result.refused ? <RefusalCard result={result} /> : <AnswerCard result={result} />}
          <LinksPanel links={result.links_used} />
          <ChunksPanel chunks={result.retrieved_chunks} linkedIds={linkedIds} />
        </>
      )}
    </article>
  );
}
