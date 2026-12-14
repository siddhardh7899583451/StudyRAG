import type { DocumentItem } from "../types";

interface DocumentsPanelProps {
  documents: DocumentItem[];
  loading: boolean;
  onUpload: (files: FileList) => void;
  onLoadSamples: () => void;
  onReindex: (id: string) => void;
  onDelete: (id: string) => void;
}

export default function DocumentsPanel({
  documents,
  loading,
  onUpload,
  onLoadSamples,
  onReindex,
  onDelete,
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
        <table>
          <thead><tr><th>Filename</th><th>Status</th><th>Pages</th><th>Chunks</th><th>Actions</th></tr></thead>
          <tbody>
            {documents.map((document) => (
              <tr key={document.id}>
                <td>{document.filename}</td>
                <td>
                  <span className={`badge ${document.status === "indexed" ? "ok" : "warn"}`}>{document.status}</span>
                  {document.error_message && <div>{document.error_message}</div>}
                </td>
                <td>{document.page_count}</td>
                <td>{document.chunk_count}</td>
                <td className="row">
                  <button className="btn secondary" onClick={() => onReindex(document.id)} disabled={loading}>Re-index</button>
                  <button className="btn danger" onClick={() => onDelete(document.id)} disabled={loading}>Delete</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
