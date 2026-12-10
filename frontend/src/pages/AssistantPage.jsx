import { useEffect, useRef, useState } from "react";
import { askQuestion } from "../services/api.js";
import ConversationItem from "../components/assistant/ConversationItem.jsx";
import QuestionForm from "../components/assistant/QuestionForm.jsx";
import EmptyState from "../components/assistant/EmptyState.jsx";
import PageHeader from "../components/ui/PageHeader.jsx";

/** Assistant page: ask a question, wait, read a cited answer or a calm refusal. */
export default function AssistantPage() {
  const [turns, setTurns] = useState([]);
  const [draft, setDraft] = useState(null);
  const nextId = useRef(0);
  const controller = useRef(null);
  const endRef = useRef(null);
  const busy = turns.some((t) => t.status === "pending");

  useEffect(() => () => controller.current?.abort(), []);
  useEffect(() => { endRef.current?.scrollIntoView?.({ behavior: "smooth", block: "end" }); }, [turns.length]);

  const patch = (id, change) => setTurns((cur) => cur.map((t) => (t.id === id ? { ...t, ...change } : t)));

  async function handleAsk(request) {
    const id = nextId.current++;
    const abort = new AbortController();
    controller.current = abort;
    setTurns((cur) => [...cur, { id, request, status: "pending" }]);
    try {
      patch(id, { status: "done", result: await askQuestion(request, abort.signal) });
    } catch (error) {
      if (error?.name === "AbortError") patch(id, { status: "cancelled" });
      else patch(id, { status: "error", error });
    }
  }

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title="Assistant">
        Ask about HR policies. Answers show the sources they were drawn from, and an answer with no valid citation is
        marked unverified. If the documents do not contain the answer, the assistant says so instead of guessing.
      </PageHeader>

      <div className="space-y-8" aria-live="off">
        {turns.length === 0 && <EmptyState onPick={(text) => setDraft({ text, id: Date.now() })} />}
        {turns.map((turn) => (
          <ConversationItem key={turn.id} turn={turn} onCancel={() => controller.current?.abort()} />
        ))}
        <div ref={endRef} />
      </div>

      <div className="mt-8 pb-4">
        <QuestionForm onSubmit={handleAsk} disabled={busy} draft={draft} />
      </div>
    </div>
  );
}
