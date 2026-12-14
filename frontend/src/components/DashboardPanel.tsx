import type { DashboardData } from "../types";
import type { AppTab } from "./types";

interface DashboardPanelProps {
  dashboard: DashboardData | null;
  loading: boolean;
  onLoadSamples: () => void;
  onNavigate: (tab: AppTab) => void;
}

export default function DashboardPanel({
  dashboard,
  loading,
  onLoadSamples,
  onNavigate,
}: DashboardPanelProps) {
  return (
    <>
      <h2>Learning Dashboard</h2>
      {!dashboard && <div className="card empty-state" role="status">Loading your learning overview…</div>}
      <div className="grid-4">
        <div className="card"><div className="stat-val">{dashboard?.total_documents ?? 0}</div><div className="stat-label">Total Documents</div></div>
        <div className="card"><div className="stat-val">{dashboard?.indexed_documents ?? 0}</div><div className="stat-label">Indexed Documents</div></div>
        <div className="card"><div className="stat-val">{dashboard?.total_questions_asked ?? 0}</div><div className="stat-label">Questions Asked</div></div>
        <div className="card"><div className="stat-val">{dashboard?.quiz_average_percent ?? 0}%</div><div className="stat-label">Quiz Avg ({dashboard?.quiz_attempts_count ?? 0} attempts)</div></div>
      </div>
      <div className="card row">
        <button className="btn" onClick={onLoadSamples} disabled={loading}>Load Built-in Sample Docs</button>
        <button className="btn secondary" onClick={() => onNavigate("chat")}>Ask a Question</button>
        <button className="btn secondary" onClick={() => onNavigate("quiz")}>Generate Quiz</button>
        <button className="btn secondary" onClick={() => onNavigate("evaluation")}>Run Benchmark</button>
      </div>
      <div className="grid-2">
        <div className="card">
          <h3>Available Study Materials</h3>
          {!dashboard ? <p className="empty-state">Loading study materials…</p> : !dashboard.materials?.length ? <p className="empty-state">No documents uploaded yet. Upload notes or load the built-in samples to get started.</p> : (
            <ul>{dashboard.materials.map((material) => <li key={material.id}>{material.filename} — <span className="badge ok">{material.status}</span> ({material.chunk_count} chunks)</li>)}</ul>
          )}
        </div>
        <div className="card">
          <h3>Recent Activity</h3>
          {!dashboard ? <p className="empty-state">Loading recent activity…</p> : !dashboard.recent_activity?.length ? <p className="empty-state">No activity yet. Ask questions, generate study cards, or complete a quiz to begin.</p> : (
            <ul>{dashboard.recent_activity.map((activity) => <li key={activity.id}><strong>{activity.action}</strong>: {activity.details}</li>)}</ul>
          )}
        </div>
      </div>
    </>
  );
}
