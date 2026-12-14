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
  const selectedIds = documentIds.filter((id) => readyDocuments.some((document) => document.id === id));
  const similarities = Array.isArray(result?.similarities) ? result.similarities as Array<Record<string, unknown>> : [];
  const differences = Array.isArray(result?.differences) ? result.differences as Array<Record<string, unknown>> : [];
  const differingPerspectives = Array.isArray(result?.different_explanations)
    ? result.different_explanations as Array<Record<string, unknown>>
    : [];

  async function handleCompare() {
    setLoading(true);
    try {
      setResult(await api.compareDocuments(selectedIds));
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
              checked={selectedIds.includes(document.id)}
              onChange={(event) => {
                setResult(null);
                setDocumentIds(event.target.checked
                  ? [...selectedIds, document.id]
                  : selectedIds.filter((id) => id !== document.id));
              }}
            />
            {document.filename}
          </label>
        ))}
        <p className="stat-label">{selectedIds.length} document(s) selected</p>
        <button className="btn" disabled={selectedIds.length < 2 || loading} onClick={handleCompare}>
          {loading ? "Comparing..." : "Compare Selected"}
        </button>
      </div>
      {!result && !loading && readyDocuments.length > 0 && selectedIds.length < 2 && <div className="card empty-state">Select at least two indexed documents to begin.</div>}
      {loading && <div className="card empty-state" role="status">Comparing concepts across selected documents…</div>}
      {result && (
        <div className="card">
          <h3>Comparison: {Array.isArray(result.documents) ? result.documents.join(" · ") : ""}</h3>
          <p className="stat-label">{String(result.note || "")}</p>

          <section className="comparison-section">
            <h4>Shared concepts</h4>
            {similarities.length === 0 ? <p className="empty-state">No shared concepts with matching cited evidence were found.</p> : similarities.map((item) => (
              <article className="citation-item" key={String(item.concept)}>
                <strong>{String(item.concept)}</strong>
                {(item.evidence as Array<Record<string, unknown>>).map((evidence) => (
                  <p key={String(evidence.document_id)}>
                    <span className="badge">{String(evidence.filename)}</span> {String(evidence.statement)}
                    <span className="source-note"> ({String(evidence.citation)})</span>
                  </p>
                ))}
              </article>
            ))}
          </section>

          <section className="comparison-section">
            <h4>Topics distinctive to selected documents</h4>
            {differences.length === 0 ? <p className="empty-state">No distinctive extracted keywords were identified.</p> : differences.map((item, index) => {
              const evidence = (item.present_in as Array<Record<string, unknown>>)[0];
              const notObserved = item.not_observed_in as Array<Record<string, unknown>>;
              return (
                <article className="citation-item" key={`${String(item.concept)}-${index}`}>
                  <strong>{String(item.concept)} <span className="badge">{String(evidence.filename)}</span></strong>
                  <p>{String(evidence.statement)} <span className="source-note">({String(evidence.citation)})</span></p>
                  <p className="source-note">Not observed in: {notObserved.map((doc) => String(doc.filename)).join(", ")}</p>
                </article>
              );
            })}
          </section>

          {differingPerspectives.length > 0 && (
            <section className="comparison-section">
              <h4>Different cited explanations of shared concepts</h4>
              {differingPerspectives.map((item) => (
                <article className="citation-item" key={String(item.concept)}>
                  <strong>{String(item.concept)}</strong>
                  {(item.perspectives as Array<Record<string, unknown>>).map((perspective) => (
                    <p key={String(perspective.document_id)}>
                      <span className="badge">{String(perspective.filename)}</span> {String(perspective.statement)}
                      <span className="source-note"> ({String(perspective.citation)})</span>
                    </p>
                  ))}
                </article>
              ))}
            </section>
          )}
        </div>
      )}
    </>
  );
}
