import { motion } from "framer-motion";
import SourcesPanel from "./SourcesPanel.jsx";
import ResultMeta from "./ResultMeta.jsx";

/**
 * Calm "no answer" card: neutral colours, a quiet pause icon, no accent. For a mixed refusal the sources
 * are only related material, never support, so they are shown without document colours.
 */
export default function RefusalCard({ result }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
      className="rounded-panel border border-dashed border-line-strong bg-surface p-6 sm:p-7"
    >
      <div className="flex items-start gap-4">
        <span aria-hidden="true" className="mt-0.5 inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-line-strong text-muted">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round"><path d="M8 5v14M16 5v14" /></svg>
        </span>
        <div className="min-w-0">
          <p className="text-sm font-bold uppercase tracking-[0.12em] text-muted">No answer from the documents</p>
          <p className="mt-2 text-lg text-ink">{result.answer}</p>
        </div>
      </div>
      {result.mixed_refusal ? (
        <>
          <p className="mt-4 text-sm text-muted">
            The assistant found related passages but could not answer the question from them. They are listed only so
            you can look yourself. They do <strong>not</strong> support an answer.
          </p>
          <SourcesPanel tone="neutral" groups={[{ label: "Related sources retrieved", citations: result.citations }]} chunks={result.retrieved_chunks} />
        </>
      ) : (
        <p className="mt-4 text-sm text-muted">
          Nothing in the uploaded policies answers this. Try rewording it, or check that the right documents are uploaded.
        </p>
      )}
      <ResultMeta result={result} />
    </motion.div>
  );
}
