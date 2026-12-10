import { motion } from "framer-motion";
import { splitAnswer } from "../../lib/answer.js";
import { groupSources } from "../../lib/sources.js";
import SourcesPanel from "./SourcesPanel.jsx";
import SourceTrail from "./SourceTrail.jsx";
import ResultMeta from "./ResultMeta.jsx";

/** An answer: text, source trail, citation chips, version footer; "Unverified" when it has no valid citation. */
export default function AnswerCard({ result }) {
  const { body, footer } = splitAnswer(result.answer);
  const groups = groupSources(result);
  return (
    <motion.div
      initial={{ opacity: 0, y: 18 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, ease: [0.22, 1, 0.36, 1] }}
      className="glass relative overflow-hidden rounded-panel p-6 shadow-lift sm:p-7"
    >
      <span aria-hidden="true" className="absolute inset-y-0 left-0 w-1.5 bg-gradient-to-b from-accent to-primary-fill" />
      {result.unverified && (
        <p role="note" className="mb-3 flex flex-wrap items-center gap-2 text-xs text-muted">
          <span className="rounded-full bg-accent-soft px-2.5 py-0.5 font-semibold text-accent-text ring-1 ring-inset ring-accent/50">
            Unverified
          </span>
          This answer has no valid citation. Check it against the documents.
        </p>
      )}
      <p className="whitespace-pre-line text-base leading-relaxed text-ink sm:text-lg">{body}</p>
      <SourceTrail groups={groups} />
      <SourcesPanel groups={groups} chunks={result.retrieved_chunks} />
      {footer && <p className="mt-5 rounded-control border border-line bg-surface p-3.5 text-xs text-muted">{footer}</p>}
      {result.unverified_citations.length > 0 && (
        <p role="note" className="mt-3 rounded-control border border-accent/40 bg-accent-soft p-3.5 text-xs text-ink">
          Check these: the answer cites places that were not in the passages given to the model:{" "}
          {result.unverified_citations.join("; ")}
        </p>
      )}
      <ResultMeta result={result} />
    </motion.div>
  );
}
