import { useState } from "react";
import { api } from "../services/api";

interface SearchPanelProps {
  onError: (error: unknown) => void;
  strategy: string;
  onStrategyChange: (strategy: string) => void;
}

export default function SearchPanel({ onError, strategy, onStrategyChange }: SearchPanelProps) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Array<Record<string, unknown>>>([]);
  const [loading, setLoading] = useState(false);

  async function handleSearch() {
    if (!query.trim()) return;
    setLoading(true);
    try {
      const response = await api.search({ query, strategy });
      setResults(response.results);
    } catch (error) {
      onError(error);
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <h2>Semantic & Hybrid Search</h2>
      <div className="card row">
        <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search concepts across all documents..." />
        <select value={strategy} onChange={(event) => onStrategyChange(event.target.value)}>
          <option value="hybrid_rerank">Hybrid + Rerank</option>
          <option value="hybrid">Hybrid (RRF)</option>
          <option value="vector">Vector Only</option>
          <option value="bm25">BM25 Keyword</option>
        </select>
        <button className="btn" onClick={handleSearch} disabled={loading || !query.trim()}>{loading ? "Searching..." : "Search"}</button>
      </div>
      {results.map((result, index) => {
        const metadata = result.metadata as Record<string, unknown>;
        return (
          <div className="card" key={String(result.id || index)}>
            <span className="badge">{String(metadata.filename || "Doc")} — Page {String(metadata.page_number || 1)}</span>
            <p>{String(result.content)}</p>
          </div>
        );
      })}
    </>
  );
}
