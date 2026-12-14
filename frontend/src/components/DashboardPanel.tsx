import type { DashboardData } from "../types";
import type { AppTab } from "./types";

interface DashboardPanelProps {
  dashboard: DashboardData | null;
  loading: boolean;
  onLoadSamples: () => void;
  onUpload: (files: FileList) => void;
  onNavigate: (tab: AppTab) => void;
}

export default function DashboardPanel({
  dashboard,
  loading,
  onLoadSamples,
  onUpload,
  onNavigate,
}: DashboardPanelProps) {
  return (
    <>
      <h2>Learning Dashboard</h2>
      {!dashboard && <div className="card empty-state" role="status">Loading your learning overview…</div>}
      {dashboard && dashboard.total_documents === 0 && (
        <div className="card onboarding-card">
          <h3>Welcome to StudyRAG</h3>
          <p>Start by loading the sample study set or adding your own course materials. Files and indexes stay on this machine.</p>
          <div className="row">
            <button className="btn" onClick={onLoadSamples} disabled={loading}>
              {loading ? "Starting sample import..." : "Load sample documents"}
            </button>
            <button className="btn secondary" onClick={() => onNavigate("documents")}>Open document library</button>
          </div>
          <label className="first-run-upload">
            Or choose files to upload
            <input
              type="file"
              multiple
              accept=".pdf,.docx,.txt,.csv,.pptx"
              disabled={loading}
              onChange={(event) => {
                if (event.currentTarget.files?.length) onUpload(event.currentTarget.files);
                event.currentTarget.value = "";
              }}
            />
          </label>
          <p className="stat-label">Indexing runs in the background. Track each file's status in Documents.</p>
        </div>
      )}
      <div className="grid-4">
        <div className="card"><div className="stat-val">{dashboard ? `${dashboard.indexed_documents} / ${dashboard.total_documents}` : "—"}</div><div className="stat-label">Documents Indexed</div></div>
        <div className="card"><div className="stat-val">{dashboard?.total_questions_asked ?? "—"}</div><div className="stat-label">Questions Asked</div></div>
        <div className="card"><div className="stat-val">{dashboard ? `${dashboard.quiz_average_percent}%` : "—"}</div><div className="stat-label">Quiz Average ({dashboard?.quiz_attempts_count ?? 0} attempts)</div></div>
        <div className="card"><div className="stat-val">{dashboard?.flashcards_total ?? "—"}</div><div className="stat-label">Flashcards Total</div></div>
        <div className="card"><div className="stat-val">{dashboard?.flashcards_mastered ?? "—"}</div><div className="stat-label">Flashcards Mastered</div></div>
        <div className="card"><div className="stat-val">{dashboard?.flashcards_due ?? "—"}</div><div className="stat-label">Flashcards Due</div></div>
      </div>
      {dashboard && dashboard.total_documents > 0 && (
        <div className="card row">
          <button className="btn" onClick={onLoadSamples} disabled={loading}>Load Built-in Sample Docs</button>
          <button className="btn secondary" onClick={() => onNavigate("chat")}>Ask a Question</button>
          <button className="btn secondary" onClick={() => onNavigate("quiz")}>Generate Quiz</button>
          <button className="btn secondary" onClick={() => onNavigate("evaluation")}>Run Benchmark</button>
        </div>
      )}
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
            <ul className="activity-list">{dashboard.recent_activity.map((activity) => (
              <li key={activity.id}>
                <strong>{activity.action.replace(/_/g, " ")}</strong>: {activity.details}
                <time dateTime={activity.created_at}>{new Date(activity.created_at).toLocaleString()}</time>
              </li>
            ))}</ul>
          )}
        </div>
      </div>
    </>
  );
}
