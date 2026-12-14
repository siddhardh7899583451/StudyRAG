import { useState } from "react";
import { api } from "../services/api";
import type { DocumentItem } from "../types";

interface ComparePanelProps {
  documents: DocumentItem[];
  onError: (error: unknown) => void;
}

export default function ComparePanel({ documents, onError }: ComparePanelProps) {
  const readyDocuments = documents.filter((document) => document.status === "indexed");
  const [documentIds, setDocumentIds] = useState<string[]>([]);
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleCompare() {
    setLoading(true);
    try {
      setResult(await api.compareDocuments(documentIds));
    } catch (error) {
      onError(error);
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <h2>Document Comparison</h2>
      <div className="card">
        <p>Select 2 or more documents to compare concepts and differences:</p>
        {readyDocuments.length === 0 ? <p className="empty-state">Upload and index at least two documents to compare them.</p> : readyDocuments.map((document) => (
          <label key={document.id} style={{ display: "block", marginBottom: 6 }}>
            <input
              type="checkbox"
              style={{ width: "auto", marginRight: 8 }}
              checked={documentIds.includes(document.id)}
              onChange={(event) => setDocumentIds(event.target.checked
                ? [...documentIds, document.id]
                : documentIds.filter((id) => id !== document.id))}
            />
            {document.filename}
          </label>
        ))}
        <button className="btn" disabled={documentIds.length < 2 || loading} onClick={handleCompare}>
          {loading ? "Comparing..." : "Compare Selected"}
        </button>
      </div>
      {!result && !loading && readyDocuments.length > 0 && documentIds.length < 2 && <div className="card empty-state">Select at least two indexed documents to begin.</div>}
      {loading && <div className="card empty-state" role="status">Comparing concepts across selected documents…</div>}
      {result && (
        <div className="card">
          <p><strong>Common Concepts:</strong> {Array.isArray(result.common_concepts) ? result.common_concepts.join(", ") : ""}</p>
          <pre style={{ whiteSpace: "pre-wrap", fontSize: "0.84rem" }}>{JSON.stringify(result, null, 2)}</pre>
        </div>
      )}
    </>
  );
}
