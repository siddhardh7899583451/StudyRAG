import { useState } from "react";
import { api } from "../services/api";

interface EvaluationPanelProps {
  onError: (error: unknown) => void;
}

export default function EvaluationPanel({ onError }: EvaluationPanelProps) {
  const [report, setReport] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleRun() {
    setLoading(true);
    try {
      setReport(await api.runEvaluation(100));
    } catch (error) {
      onError(error);
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <h2>RAG Evaluation Benchmark</h2>
      <div className="card row">
        <button className="btn" onClick={handleRun} disabled={loading}>
          {loading ? "Running benchmark..." : "Run 100-Item Benchmark"}
        </button>
      </div>
      {!report && !loading && <div className="card empty-state"><h3>No benchmark run yet</h3><p>Index the built-in samples or your own documents before running the retrieval comparison.</p></div>}
      {loading && <div className="card empty-state" role="status">Evaluating retrieval strategies against the selected dataset…</div>}
      {report && Array.isArray(report.strategies) && (
        <div className="card">
          <table>
            <thead><tr><th>Strategy</th><th>Hit Rate</th><th>MRR</th><th>nDCG</th><th>Precision</th><th>Recall</th><th>Latency (ms)</th></tr></thead>
            <tbody>
              {(report.strategies as Array<Record<string, unknown>>).map((strategy) => (
                <tr key={String(strategy.strategy)}>
                  <td><strong>{String(strategy.strategy)}</strong></td>
                  <td>{String(strategy.hit_rate)}</td>
                  <td>{String(strategy.mrr)}</td>
                  <td>{String(strategy.ndcg)}</td>
                  <td>{String(strategy.context_precision)}</td>
                  <td>{String(strategy.context_recall)}</td>
                  <td>{String(strategy.avg_retrieval_latency_ms)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
