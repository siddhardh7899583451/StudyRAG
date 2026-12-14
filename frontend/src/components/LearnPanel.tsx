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

  useEffect(() => {
    if (!active) return;
    api.topics().then(setTopics).catch(onError);
  }, [active]);

  async function handleExplain() {
    if (!topic.trim()) return;
    try {
      setExplainResult(await api.explain(topic, difficulty));
    } catch (error) {
      onError(error);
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
        <button className="btn" onClick={handleExplain} disabled={!topic.trim()}>Explain</button>
      </div>
      {explainResult && (
        <div className="card">
          <h3>{String(explainResult.topic)} ({String(explainResult.level)})</h3>
          <p><strong>Analogy:</strong> {String(explainResult.analogy)}</p>
          <p><strong>Definition:</strong> {String(explainResult.technical_definition)}</p>
          <pre style={{ background: "#0f172a", padding: 12, borderRadius: 8 }}>{String(explainResult.mermaid_diagram || "")}</pre>
        </div>
      )}
      <div className="card">
        <h3>Auto-Identified Topics</h3>
        {topics.map((item, index) => (
          <div key={index} style={{ marginBottom: 10 }}>
            <strong>{String(item.topic)}</strong> ({String(item.chunk_count)} chunks) — {String(item.description)}
          </div>
        ))}
      </div>
    </>
  );
}
