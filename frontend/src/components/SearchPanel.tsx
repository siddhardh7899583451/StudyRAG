import { useState } from "react";
import { api } from "../services/api";

interface SearchPanelProps {
  hasIndexedDocuments: boolean;
  onNavigateToDocuments: () => void;
  onError: (error: unknown) => void;
  strategy: string;
  onStrategyChange: (strategy: string) => void;
}

export default function SearchPanel({ hasIndexedDocuments, onNavigateToDocuments, onError, strategy, onStrategyChange }: SearchPanelProps) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Array<Record<string, unknown>>>([]);
  const [loading, setLoading] = useState(false);
  const [hasSearched, setHasSearched] = useState(false);
  const [searchMeta, setSearchMeta] = useState<{ strategy: string; latency_ms: number } | null>(null);

  async function handleSearch() {
    if (!query.trim()) return;
    setLoading(true);
    try {
      const response = await api.search({ query, strategy });
      setResults(response.results);
      setSearchMeta({ strategy: response.strategy, latency_ms: response.latency_ms });
      setHasSearched(true);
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
      {searchMeta && <p className="response-metadata"><span className="badge">Strategy: {searchMeta.strategy}</span><span className="badge">Latency: {searchMeta.latency_ms} ms</span><span className="badge">Results: {results.length}</span></p>}
      {loading && <div className="card empty-state" role="status">Searching indexed study materials…</div>}
      {!loading && hasSearched && results.length === 0 && <div className="card empty-state"><h3>No matching passages</h3><p>Try a different query or index more relevant study materials.</p></div>}
      {!hasSearched && <div className="card empty-state">
        <p>{hasIndexedDocuments ? "Search across indexed document passages with vector, keyword, or hybrid retrieval." : "Add study materials before searching, or load the built-in sample documents to explore."}</p>
        {!hasIndexedDocuments && <button className="btn secondary" onClick={onNavigateToDocuments}>Open Documents</button>}
      </div>}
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
