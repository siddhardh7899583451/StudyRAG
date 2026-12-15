import { useState } from "react";
import { api } from "../services/api";
import type { AskResponse, Citation, Conversation } from "../types";

interface ChatPanelProps {
  activeConversation: Conversation | null;
  difficulty: string;
  hasIndexedDocuments: boolean;
  loading: boolean;
  onConversationChange: (conversation: Conversation) => void;
  onDifficultyChange: (difficulty: string) => void;
  onError: (error: unknown) => void;
  onLoadingChange: (loading: boolean) => void;
  onNavigateToDocuments: () => void;
  onRefresh: () => Promise<void>;
  strategy: string;
  onStrategyChange: (strategy: string) => void;
}

export default function ChatPanel({
  activeConversation,
  difficulty,
  hasIndexedDocuments,
  loading,
  onConversationChange,
  onDifficultyChange,
  onError,
  onLoadingChange,
  onNavigateToDocuments,
  onRefresh,
  strategy,
  onStrategyChange,
}: ChatPanelProps) {
  const [query, setQuery] = useState("");
  const [citations, setCitations] = useState<Citation[]>([]);
  const [lastMeta, setLastMeta] = useState<Partial<AskResponse> | null>(null);

  async function handleAsk() {
    if (!query.trim()) return;
    onLoadingChange(true);
    try {
      let conversationId = activeConversation?.id;
      if (!conversationId) {
        const created = await api.createConversation("Study Session");
        conversationId = created.id;
        onConversationChange(created);
      }
      const response = await api.ask({
        query,
        conversation_id: conversationId,
        strategy,
        difficulty_level: difficulty,
      });
      setCitations(response.citations);
      setLastMeta(response);
      setQuery("");
      onConversationChange(await api.getConversation(conversationId));
      await onRefresh();
    } catch (error) {
      onError(error);
    } finally {
      onLoadingChange(false);
    }
  }

  async function handleNewChat() {
    try {
      const conversation = await api.createConversation("New Session");
      setCitations([]);
      setLastMeta(null);
      onConversationChange(conversation);
      await onRefresh();
    } catch (error) {
      onError(error);
    }
  }

  async function handleClearChat() {
    if (!activeConversation) return;
    try {
      onConversationChange(await api.clearConversation(activeConversation.id));
      setCitations([]);
      setLastMeta(null);
    } catch (error) {
      onError(error);
    }
  }

  return (
    <div className="chat-shell">
      <div>
        <div className="card row">
          <select value={strategy} onChange={(event) => onStrategyChange(event.target.value)} style={{ width: 180 }}>
            <option value="hybrid_rerank">Hybrid + Rerank</option>
            <option value="hybrid">Hybrid (RRF)</option>
            <option value="vector">Vector Only</option>
            <option value="bm25">BM25 Keyword</option>
          </select>
          <select value={difficulty} onChange={(event) => onDifficultyChange(event.target.value)} style={{ width: 180 }}>
            <option value="absolute_beginner">Absolute Beginner</option>
            <option value="beginner">Beginner</option>
            <option value="intermediate">Intermediate</option>
            <option value="advanced">Advanced</option>
          </select>
          <button className="btn secondary" onClick={handleNewChat}>New Chat</button>
          {activeConversation && <button className="btn secondary" onClick={handleClearChat}>Clear</button>}
        </div>

        <div className="card" style={{ minHeight: 340 }}>
          {(activeConversation?.messages || []).length === 0 && (
            <div className="empty-state">
              <h3>{loading ? "Finding supporting evidence…" : hasIndexedDocuments ? "Start a study conversation" : "Add study material to get started"}</h3>
              <p>{loading ? "Searching your indexed materials and preparing an answer." : hasIndexedDocuments ? "Ask a question grounded in your uploaded study materials. Answers include source citations when evidence is available." : "Upload a file or load the built-in sample documents before asking evidence-based questions."}</p>
              {!hasIndexedDocuments && !loading && <button className="btn secondary" onClick={onNavigateToDocuments}>Open Documents</button>}
            </div>
          )}
          {(activeConversation?.messages || []).map((message) => (
            <div key={message.id} style={{ marginBottom: 14, padding: 10, borderRadius: 8, background: message.role === "user" ? "#0f172a" : "#273449" }}>
              <strong>{message.role === "user" ? "You" : `StudyRAG (${message.mode})`}</strong>
              <div style={{ whiteSpace: "pre-wrap", marginTop: 6 }}>{message.content}</div>
            </div>
          ))}
        </div>

        <div className="card row">
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Ask a question from your documents..."
            onKeyDown={(event) => event.key === "Enter" && handleAsk()}
          />
          <button className="btn" onClick={handleAsk} disabled={loading}>{loading ? "Thinking..." : "Ask"}</button>
        </div>
      </div>

      <div className="card">
        <h3>Evidence & Citations</h3>
        {lastMeta && (
          <div className="response-metadata" aria-label="Answer metadata">
            <span className="badge">Strategy: {lastMeta.retrieval_strategy}</span>
            <span className={`badge ${lastMeta.mode === "lm_studio" ? "ok" : "warn"}`}>Mode: {lastMeta.mode}</span>
            <span className="badge">Citations: {citations.length}</span>
            <span className="badge">Retrieval latency: {lastMeta.retrieval_latency_ms ?? "—"} ms</span>
            <span className="badge">Generation latency: {lastMeta.generation_latency_ms ?? "—"} ms</span>
            {lastMeta.mode === "lm_studio" && <span className="badge">Model: {lastMeta.model}</span>}
            <span className="badge">Confidence: {lastMeta.confidence}</span>
          </div>
        )}
        {citations.length === 0 ? <p style={{ color: "var(--muted)" }}>Citations appear here after asking a question.</p> : citations.map((citation) => (
          <div className="citation-item" key={citation.index}>
            <strong>[Source {citation.index}] {citation.filename} (Page {citation.page_number})</strong>
            <p style={{ margin: "6px 0 0", color: "var(--muted)" }}>{citation.snippet}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
