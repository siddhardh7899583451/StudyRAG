import type { DocumentItem } from "../types";

interface DocumentsPanelProps {
  documents: DocumentItem[];
  loading: boolean;
  onUpload: (files: FileList) => void;
  onLoadSamples: () => void;
  onReindex: (id: string) => void;
  onDelete: (id: string) => void;
  onExportSummary: (id: string) => Promise<void>;
}

export default function DocumentsPanel({
  documents,
  loading,
  onUpload,
  onLoadSamples,
  onReindex,
  onDelete,
  onExportSummary,
}: DocumentsPanelProps) {
  return (
    <>
      <h2>Document Library</h2>
      <div className="card row">
        <input
          type="file"
          multiple
          accept=".pdf,.docx,.txt,.csv,.pptx"
          disabled={loading}
          onChange={(event) => {
            if (event.target.files?.length) onUpload(event.target.files);
            event.currentTarget.value = "";
          }}
        />
        <button className="btn secondary" onClick={onLoadSamples} disabled={loading}>Load Samples</button>
      </div>
      <div className="card">
        {documents.length === 0 ? (
          <div className="empty-state">
            <h3>Your document library is empty</h3>
            <p>Choose course notes with the file picker above, or select <strong>Load Samples</strong> to explore StudyRAG with included materials.</p>
            <p>After upload, extraction and indexing run in the background; you can follow progress here.</p>
          </div>
        ) : <table>
          <thead><tr><th>Filename</th><th>Status</th><th>Pages</th><th>Chunks</th><th>Actions</th></tr></thead>
          <tbody>
            {documents.map((document) => (
              <tr key={document.id}>
                <td>{document.filename}</td>
                <td>
                  <span className={`badge ${document.status === "indexed" ? "ok" : document.status === "error" ? "danger" : "warn"}`}>{document.status}</span>
                  {(document.status === "pending" || document.status === "processing") && (
                    <div className="progress-copy" role="status" aria-live="polite">{document.extraction_status === "completed" ? "Building search indexes…" : "Extracting document text…"}</div>
                  )}
                  {document.error_message && <div className="progress-copy" role="alert">{document.error_message}</div>}
                </td>
                <td>{document.page_count}</td>
                <td>{document.chunk_count}</td>
                <td className="row">
                  <button className="btn secondary" onClick={() => onReindex(document.id)} disabled={loading || document.status === "processing" || document.status === "pending"}>Re-index</button>
                  <button className="btn secondary" onClick={() => void onExportSummary(document.id)} disabled={loading || document.status !== "indexed"}>Export summary</button>
                  <button className="btn danger" onClick={() => onDelete(document.id)} disabled={loading || document.status === "processing" || document.status === "pending"}>Delete</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>}
      </div>
    </>
  );
}
