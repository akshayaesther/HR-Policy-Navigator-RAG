import { useCallback, useEffect, useState } from "react";
import { motion } from "framer-motion";
import { getQuality } from "../services/api.js";
import NumbersTable from "../components/quality/NumbersTable.jsx";
import RefusalChart from "../components/quality/RefusalChart.jsx";
import RetrievalChart from "../components/quality/RetrievalChart.jsx";
import ErrorMessage from "../components/ui/ErrorMessage.jsx";
import PageHeader from "../components/ui/PageHeader.jsx";
import Spinner from "../components/ui/Spinner.jsx";
import { percent } from "../lib/format.js";

function Card({ title, children }) {
  return (
    <motion.section
      initial={{ opacity: 0, y: 18 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, ease: [0.22, 1, 0.36, 1] }}
      className="glass rounded-panel p-6 shadow-lift sm:p-7"
    >
      <h2 className="text-xl font-semibold text-ink">{title}</h2>
      <div className="mt-5">{children}</div>
    </motion.section>
  );
}

/** Quality page: saved evaluation numbers, read through GET /quality. Nothing is recomputed here. */
export default function QualityPage() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  const load = useCallback(async () => {
    setError(null);
    try { setData(await getQuality()); } catch (e) { setError(e); }
  }, []);
  useEffect(() => { load(); }, [load]);

  const hasAnything = data?.datasets.some((d) => d.retrieval.length || d.full_pipeline);

  return (
    <div>
      <PageHeader title="Quality">
        How well retrieval and the full assistant did on the saved evaluation runs. These are the numbers from the
        result files, not live measurements.
      </PageHeader>
      {error && <ErrorMessage error={error} onRetry={load} />}
      {!data && !error && <p className="flex items-center gap-2 text-sm text-muted"><Spinner className="h-4 w-4" /> Loading results…</p>}
      {data && (
        <div className="space-y-6">
          <p role="note" className="rounded-card border border-accent/50 border-l-4 border-l-accent bg-accent-soft p-4 text-sm text-ink">{data.note}</p>
          {!hasAnything && (
            <div className="glass rounded-panel p-12 text-center">
              <p className="font-display text-xl font-semibold text-ink">No saved evaluation results found</p>
              <p className="mt-1 text-sm text-muted">Run <code>python -m backend.evaluation.evaluate --full --heldout</code> to create them.</p>
            </div>
          )}
          {data.datasets.filter((d) => d.retrieval.length).map((d) => (
            <Card key={d.key} title={`Retrieval modes: ${d.label}${d.question_count ? ` (n=${d.question_count})` : ""}`}>
              <RetrievalChart rows={d.retrieval} title={`Hit@5 and MRR by retrieval mode, ${d.label}`} />
              <div className="mt-4"><NumbersTable dataset={d} /></div>
            </Card>
          ))}
          {data.datasets.some((d) => d.full_pipeline) && (
            <Card title="Refusals and answers (full pipeline, 7B model)">
              <RefusalChart datasets={data.datasets} />
              <ul className="mt-5 grid gap-3 text-sm text-ink sm:grid-cols-2">
                {data.datasets.filter((d) => d.full_pipeline).map((d) => (
                  <li key={d.key} className="rounded-card border border-line bg-surface p-4">
                    <strong>{d.label}:</strong> refusal accuracy {percent(d.full_pipeline.refusal_accuracy)}, answer correctness{" "}
                    {percent(d.full_pipeline.answer_correctness)}, generation errors {d.full_pipeline.generation_errors}.
                  </li>
                ))}
              </ul>
              <p className="mt-3 text-xs text-muted">
                Refusal accuracy is the share of questions where the assistant refused exactly when it should (and answered otherwise).
                The original-30 figures were tuned on, so they are optimistic; the held-out set is easy.
              </p>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
