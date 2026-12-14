import { useEffect, useState } from "react";
import { api } from "../services/api";

interface SettingsPanelProps {
  active: boolean;
  onError: (error: unknown) => void;
  onMessage: (message: string) => void;
}

export default function SettingsPanel({ active, onError, onMessage }: SettingsPanelProps) {
  const [settings, setSettings] = useState<Record<string, unknown>>({});
  const [health, setHealth] = useState<Record<string, unknown>>({});
  const [loading, setLoading] = useState(false);
  const [initialLoading, setInitialLoading] = useState(false);

  useEffect(() => {
    if (!active) return;
    setInitialLoading(true);
    Promise.all([api.getSettings(), api.health()])
      .then(([settingsData, healthData]) => {
        setSettings(settingsData);
        setHealth(healthData);
      })
      .catch(onError)
      .finally(() => setInitialLoading(false));
  }, [active]);

  async function handleSave() {
    const retrievalTopK = Number(settings.retrieval_top_k);
    if (!Number.isInteger(retrievalTopK) || retrievalTopK < 1 || retrievalTopK > 20) {
      onMessage("Retrieval top K must be an integer between 1 and 20.");
      return;
    }

    setLoading(true);
    try {
      const updated = await api.updateSettings({
        ollama_model: String(settings.ollama_model ?? ""),
        ollama_base_url: String(settings.ollama_base_url ?? ""),
        enable_reranker: Boolean(settings.enable_reranker),
        enable_context_compression: Boolean(settings.enable_context_compression),
        retrieval_top_k: retrievalTopK,
      });
      setSettings(updated);
      onMessage("Settings saved.");
    } catch (error) {
      onError(error);
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <h2>System Settings & Health</h2>
      {initialLoading && <div className="card empty-state" role="status">Loading system settings and health…</div>}
      <div className="card settings-form">
        <label>
          Ollama model
          <input
            value={String(settings.ollama_model ?? "")}
            onChange={(event) => setSettings({ ...settings, ollama_model: event.target.value })}
          />
        </label>
        <label>
          Ollama base URL
          <input
            value={String(settings.ollama_base_url ?? "")}
            onChange={(event) => setSettings({ ...settings, ollama_base_url: event.target.value })}
          />
        </label>
        <label>
          Retrieval top K (1-20)
          <input
            type="number"
            min={1}
            max={20}
            value={String(settings.retrieval_top_k ?? 5)}
            onChange={(event) => setSettings({ ...settings, retrieval_top_k: Number(event.target.value) })}
          />
        </label>
        <label>
          <input
            type="checkbox"
            checked={Boolean(settings.enable_reranker)}
            onChange={(event) => setSettings({ ...settings, enable_reranker: event.target.checked })}
          />
          Enable reranker
        </label>
        <label>
          <input
            type="checkbox"
            checked={Boolean(settings.enable_context_compression)}
            onChange={(event) => setSettings({ ...settings, enable_context_compression: event.target.checked })}
          />
          Enable context compression
        </label>
        <button className="btn" onClick={handleSave} disabled={loading || initialLoading}>
          {loading ? "Saving..." : "Save settings"}
        </button>
        <pre style={{ whiteSpace: "pre-wrap" }}>{JSON.stringify({ health, settings }, null, 2)}</pre>
      </div>
    </>
  );
}
