import { useEffect, useState } from "react";
import { api } from "../services/api";

interface SettingsPanelProps {
  active: boolean;
  onError: (error: unknown) => void;
  onMessage: (message: string) => void;
}

export default function SettingsPanel({ active, onError, onMessage }: SettingsPanelProps) {
  const [settings, setSettings] = useState<Record<string, unknown>>({});
  const [connection, setConnection] = useState<Record<string, unknown>>({});
  const [models, setModels] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [initialLoading, setInitialLoading] = useState(false);
  const configuredModel = String(settings.lm_studio_model ?? "");
  const connectionAvailable = connection.available === true;
  const connectionError = typeof connection.error === "string" ? connection.error : "";

  useEffect(() => {
    if (!active) return;
    setInitialLoading(true);
    Promise.all([api.getSettings(), api.health()])
      .then(([settingsData, healthData]) => {
        setSettings(settingsData);
        const llmConnection = (healthData.lm_studio ?? {}) as Record<string, unknown>;
        setConnection(llmConnection);
        setModels(Array.isArray(llmConnection.models) ? llmConnection.models.map(String) : []);
      })
      .catch(onError)
      .finally(() => setInitialLoading(false));
  }, [active]);

  async function handleConnect() {
    setLoading(true);
    try {
      await api.updateSettings({
        lm_studio_base_url: String(settings.lm_studio_base_url ?? "").trim(),
      });
      const result = await api.localModels();
      setConnection(result);
      setModels(Array.isArray(result.models) ? result.models.map(String) : []);
      if (result.available) {
        onMessage(`Connected to LM Studio. ${Array.isArray(result.models) ? result.models.length : 0} loaded model(s) found.`);
      } else {
        onMessage(`Could not connect to LM Studio: ${String(result.error || "Check that the local server is running.")}`);
      }
    } catch (error) {
      onError(error);
    } finally {
      setLoading(false);
    }
  }

  async function handleSave() {
    const retrievalTopK = Number(settings.retrieval_top_k);
    if (!Number.isInteger(retrievalTopK) || retrievalTopK < 1 || retrievalTopK > 20) {
      onMessage("Retrieval top K must be an integer between 1 and 20.");
      return;
    }

    setLoading(true);
    try {
      const updated = await api.updateSettings({
        lm_studio_model: String(settings.lm_studio_model ?? ""),
        lm_studio_base_url: String(settings.lm_studio_base_url ?? ""),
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
          LM Studio model
          <select
            value={configuredModel}
            onChange={(event) => setSettings({ ...settings, lm_studio_model: event.target.value })}
          >
            {!models.includes(configuredModel) && configuredModel && (
              <option value={configuredModel}>
                {configuredModel} (not currently loaded)
              </option>
            )}
            {models.map((model) => <option key={model} value={model}>{model}</option>)}
            {!settings.lm_studio_model && <option value="">Connect to LM Studio to load models</option>}
          </select>
        </label>
        <label>
          LM Studio server URL
          <input
            type="url"
            placeholder="http://localhost:1234/v1"
            value={String(settings.lm_studio_base_url ?? "")}
            onChange={(event) => setSettings({ ...settings, lm_studio_base_url: event.target.value })}
          />
        </label>
        <div className="row">
          <button className="btn secondary" onClick={handleConnect} disabled={loading || initialLoading}>
            {loading ? "Connecting..." : "Connect / refresh models"}
          </button>
          <span className={`badge ${connectionAvailable ? "ok" : "warn"}`}>
            {connectionAvailable ? "Connected" : "Not connected"}
          </span>
        </div>
        {!connectionAvailable && connectionError && (
          <p role="status" style={{ color: "var(--muted)" }}>
            {connectionError}. Start LM Studio’s local server and make sure its OpenAI-compatible API is enabled.
          </p>
        )}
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
        <pre style={{ whiteSpace: "pre-wrap" }}>{JSON.stringify({ lm_studio: connection, settings }, null, 2)}</pre>
      </div>
    </>
  );
}
