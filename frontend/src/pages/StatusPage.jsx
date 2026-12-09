import { useCallback, useEffect, useState } from "react";
import { getHealth, getMetrics } from "../services/api.js";
import StatCard from "../components/status/StatCard.jsx";
import Button from "../components/ui/Button.jsx";
import ErrorMessage from "../components/ui/ErrorMessage.jsx";
import PageHeader from "../components/ui/PageHeader.jsx";
import Spinner from "../components/ui/Spinner.jsx";
import { formatLatency } from "../lib/answer.js";
import { percent } from "../lib/format.js";

/** Status page: backend health and the /ask counters since the backend started. */
export default function StatusPage() {
  const [state, setState] = useState({ loading: true, health: null, metrics: null, error: null });

  const load = useCallback(async () => {
    setState((s) => ({ ...s, loading: true, error: null }));
    try {
      const [health, metrics] = await Promise.all([getHealth(), getMetrics()]);
      setState({ loading: false, health, metrics, error: null });
    } catch (error) {
      setState({ loading: false, health: null, metrics: null, error });
    }
  }, []);
  useEffect(() => { load(); }, [load]);

  const { loading, health, metrics, error } = state;
  const empty = metrics && metrics.request_count === 0;

  return (
    <div>
      <PageHeader title="Status">
        Is the backend up, and how has it been doing since it last started? The counters reset when the backend restarts.
      </PageHeader>
      <div className="mb-6 flex flex-wrap items-center gap-3">
        <Button variant="secondary" onClick={load} disabled={loading}>Refresh</Button>
        {loading && <Spinner className="h-4 w-4" />}
        {health && (
          <span className="inline-flex items-center gap-2 rounded-full border border-success/40 bg-success-soft px-3.5 py-1.5 text-sm font-semibold text-success">
            <span aria-hidden="true" className="h-2 w-2 rounded-full bg-current" />
            Backend {health.status} ({health.environment})
          </span>
        )}
      </div>
      {error && <ErrorMessage error={error} onRetry={load} />}
      {empty && (
        <p className="glass mb-5 rounded-card p-4 text-sm text-muted">
          No questions have been asked since the backend started, so there is nothing to average yet.
        </p>
      )}
      {metrics && (
        <div role="group" className="grid gap-5 sm:grid-cols-3" aria-label="Request statistics">
          <StatCard delay={0} label="Questions asked" value={metrics.request_count}
            hint={metrics.error_count ? `${metrics.error_count} failed (Ollama down or too slow)` : "none failed"} />
          <StatCard delay={0.08} label="Median answer time" value={metrics.median_latency_ms === null ? "—" : formatLatency(metrics.median_latency_ms)}
            hint="Completed questions only; refusals before the model are fast" />
          <StatCard delay={0.16} label="Refusal rate" value={metrics.refusal_rate === null ? "—" : percent(metrics.refusal_rate)}
            hint={`${metrics.refused_count} of ${metrics.request_count - metrics.error_count} completed questions refused`} />
        </div>
      )}
    </div>
  );
}
