import CitationChips from "./CitationChips.jsx";
import ResultMeta from "./ResultMeta.jsx";

/** Calm "no answer" card. For a mixed refusal the sources are only related material, never support. */
export default function RefusalCard({ result }) {
  return (
    <div className="rounded-2xl border border-slate-300 bg-slate-100 p-5">
      <p className="text-sm font-semibold text-slate-700">No answer from the documents</p>
      <p className="mt-1 text-slate-900">{result.answer}</p>
      {result.mixed_refusal ? (
        <>
          <p className="mt-3 text-sm text-slate-600">
            The assistant found related passages but could not answer the question from them. They are listed only so
            you can look yourself. They do <strong>not</strong> support an answer.
          </p>
          <CitationChips citations={result.citations} label="Related sources retrieved" />
        </>
      ) : (
        <p className="mt-3 text-sm text-slate-600">
          Nothing in the uploaded policies answers this. Try rewording it, or check that the right documents are uploaded.
        </p>
      )}
      <ResultMeta result={result} />
    </div>
  );
}
