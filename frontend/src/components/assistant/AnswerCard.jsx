import { splitAnswer } from "../../lib/answer.js";
import CitationChips from "./CitationChips.jsx";
import ResultMeta from "./ResultMeta.jsx";

/** A normal, supported answer: text, citation chips and the "Policy version(s) used" footer. */
export default function AnswerCard({ result }) {
  const { body, footer } = splitAnswer(result.answer);
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="whitespace-pre-line text-slate-900">{body}</p>
      <CitationChips citations={result.citations} label="Sources" />
      {footer && <p className="mt-4 rounded-lg bg-slate-50 p-3 text-xs text-slate-600">{footer}</p>}
      {result.unverified_citations.length > 0 && (
        <p role="note" className="mt-3 rounded-lg bg-amber-50 p-3 text-xs text-amber-900">
          Check these: the answer cites places that were not in the passages given to the model:{" "}
          {result.unverified_citations.join("; ")}
        </p>
      )}
      <ResultMeta result={result} />
    </div>
  );
}
