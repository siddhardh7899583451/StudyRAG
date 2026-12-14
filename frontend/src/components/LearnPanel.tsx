import { useEffect, useState } from "react";
import { api } from "../services/api";

interface LearnPanelProps {
  active: boolean;
  difficulty: string;
  onDifficultyChange: (difficulty: string) => void;
  onError: (error: unknown) => void;
  topic: string;
  onTopicChange: (topic: string) => void;
}

export default function LearnPanel({
  active,
  difficulty,
  onDifficultyChange,
  onError,
  topic,
  onTopicChange,
}: LearnPanelProps) {
  const [explainResult, setExplainResult] = useState<Record<string, unknown> | null>(null);
  const [topics, setTopics] = useState<Array<Record<string, unknown>>>([]);
  const [loading, setLoading] = useState(false);
  const [topicsLoading, setTopicsLoading] = useState(false);

  useEffect(() => {
    if (!active) return;
    setTopicsLoading(true);
    api.topics().then(setTopics).catch(onError).finally(() => setTopicsLoading(false));
  }, [active]);

  async function handleExplain() {
    if (!topic.trim()) return;
    setLoading(true);
    try {
      setExplainResult(await api.explain(topic, difficulty));
    } catch (error) {
      onError(error);
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <h2>Beginner Learning Mode & Topic Intelligence</h2>
      <div className="card row">
        <input value={topic} onChange={(event) => onTopicChange(event.target.value)} placeholder="Topic to explain..." />
        <select value={difficulty} onChange={(event) => onDifficultyChange(event.target.value)} style={{ width: 200 }}>
          <option value="absolute_beginner">Absolute Beginner</option>
          <option value="beginner">Beginner</option>
          <option value="intermediate">Intermediate</option>
          <option value="advanced">Advanced</option>
        </select>
        <button className="btn" onClick={handleExplain} disabled={loading || !topic.trim()}>{loading ? "Preparing explanation..." : "Explain"}</button>
      </div>
      {explainResult && (
        <div className="card">
          <h3>{String(explainResult.topic)} ({String(explainResult.level)})</h3>
          <p style={{ whiteSpace: "pre-wrap" }}>{String(explainResult.summary_text || "No explanation could be prepared from the available material.")}</p>
          <p><strong>Analogy:</strong> {String(explainResult.analogy)}</p>
          <p><strong>Definition:</strong> {String(explainResult.technical_definition)}</p>
          {Array.isArray(explainResult.terminology) && explainResult.terminology.length > 0 && (
            <div>
              <h4>Key terms</h4>
              <ul>{(explainResult.terminology as Array<Record<string, unknown>>).map((item, index) => (
                <li key={index}><strong>{String(item.term)}:</strong> {String(item.context)}</li>
              ))}</ul>
            </div>
          )}
          {Array.isArray(explainResult.citations) && explainResult.citations.length > 0 && (
            <div>
              <h4>Evidence</h4>
              {(explainResult.citations as Array<Record<string, unknown>>).map((item) => (
                <p key={String(item.index)} className="citation-item">
                  <strong>[{String(item.index)}] {String(item.filename)} (Page {String(item.page_number)})</strong><br />
                  {String(item.snippet)}
                </p>
              ))}
            </div>
          )}
          <pre style={{ background: "#0f172a", padding: 12, borderRadius: 8 }}>{String(explainResult.mermaid_diagram || "")}</pre>
        </div>
      )}
      {!explainResult && !loading && <div className="card empty-state"><p>Choose a topic to see a concise explanation grounded in your indexed documents.</p></div>}
      <div className="card">
        <h3>Auto-Identified Topics</h3>
        {topicsLoading ? <p className="empty-state" role="status">Finding topics in your indexed materials…</p> : topics.length === 0 ? <p className="empty-state">Upload and index study materials to discover topics.</p> : topics.map((item, index) => (
          <div key={index} style={{ marginBottom: 10 }}>
            <strong>{String(item.topic)}</strong> ({String(item.chunk_count)} chunks) — {String(item.description)}
          </div>
        ))}
      </div>
    </>
  );
}
