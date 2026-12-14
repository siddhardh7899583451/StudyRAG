import { useEffect, useState } from "react";
import ChatPanel from "./components/ChatPanel";
import ComparePanel from "./components/ComparePanel";
import DashboardPanel from "./components/DashboardPanel";
import DocumentsPanel from "./components/DocumentsPanel";
import EvaluationPanel from "./components/EvaluationPanel";
import FlashcardsPanel from "./components/FlashcardsPanel";
import LearnPanel from "./components/LearnPanel";
import QuizPanel from "./components/QuizPanel";
import SearchPanel from "./components/SearchPanel";
import SettingsPanel from "./components/SettingsPanel";
import type { AppTab } from "./components/types";
import { api } from "./services/api";
import type { Conversation, DashboardData, DocumentItem } from "./types";

const navigation: Array<[AppTab, string]> = [
  ["dashboard", "Dashboard"],
  ["documents", "Documents"],
  ["chat", "Study Chat"],
  ["search", "Semantic Search"],
  ["learn", "Beginner & Topics"],
  ["quiz", "Quiz & Mock Exam"],
  ["flashcards", "Flashcards"],
  ["compare", "Compare Docs"],
  ["evaluation", "Evaluation"],
  ["settings", "Settings"],
];

export default function App() {
  const [tab, setTab] = useState<AppTab>("dashboard");
  const [statusMsg, setStatusMsg] = useState("");
  const [loading, setLoading] = useState(false);
  const [dashboard, setDashboard] = useState<DashboardData | null>(null);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [activeConversation, setActiveConversation] = useState<Conversation | null>(null);
  const [topic, setTopic] = useState("Bias-Variance Tradeoff");
  const [difficulty, setDifficulty] = useState("beginner");
  const [strategy, setStrategy] = useState("hybrid_rerank");

  function reportError(error: unknown) {
    setStatusMsg(error instanceof Error ? error.message : "The request failed. Please try again.");
  }

  async function refreshCore() {
    try {
      const [dashboardData, documentList, conversationList] = await Promise.all([
        api.dashboard(),
        api.listDocuments(),
        api.listConversations(),
      ]);
      setDashboard(dashboardData);
      setDocuments(documentList);
      if (conversationList.length > 0 && !activeConversation) {
        setActiveConversation(await api.getConversation(conversationList[0].id));
      }
    } catch (error) {
      reportError(error);
    }
  }

  useEffect(() => {
    void refreshCore();
  }, []);

  async function handleLoadSamples() {
    setLoading(true);
    setStatusMsg("Loading and indexing sample documents...");
    try {
      const result = await api.loadSamples();
      setStatusMsg(`Sample indexing complete: ${result.loaded.length} loaded; ${result.skipped.length} skipped.`);
      await refreshCore();
    } catch (error) {
      reportError(error);
    } finally {
      setLoading(false);
    }
  }

  async function handleUpload(files: FileList) {
    const fileCount = files.length;
    setLoading(true);
    setStatusMsg(`Uploading and indexing ${fileCount} file(s)...`);
    try {
      const result = await api.uploadDocuments(files);
      const indexedCount = result.uploaded.filter((document) => document.status === "indexed").length;
      const failureDetails = [
        ...result.errors.map((item) => `${item.filename}: ${item.error}`),
        ...result.uploaded
          .filter((document) => document.status !== "indexed")
          .map((document) => `${document.filename}: ${document.error_message || "Indexing failed."}`),
      ];
      setStatusMsg(
        `Indexing complete: ${indexedCount} indexed; ${fileCount - indexedCount} failed.` +
          (failureDetails.length ? ` ${failureDetails.join(" ")}` : ""),
      );
      await refreshCore();
    } catch (error) {
      reportError(error);
    } finally {
      setLoading(false);
    }
  }

  async function handleReindex(documentId: string) {
    setLoading(true);
    setStatusMsg("Re-indexing document...");
    try {
      const result = await api.reindexDocument(documentId);
      setStatusMsg(result.status === "indexed" ? "Document re-indexed." : `Re-indexing failed: ${result.error_message || result.status}`);
      await refreshCore();
    } catch (error) {
      reportError(error);
    } finally {
      setLoading(false);
    }
  }

  async function handleDelete(documentId: string) {
    setLoading(true);
    try {
      await api.deleteDocument(documentId);
      setStatusMsg("Document deleted.");
      await refreshCore();
    } catch (error) {
      reportError(error);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand">StudyRAG</div>
        {navigation.map(([key, label]) => (
          <button
            key={key}
            className={`nav-btn ${tab === key ? "active" : ""}`}
            onClick={() => setTab(key)}
          >
            {label}
          </button>
        ))}
      </aside>

      <main className="main">
        {statusMsg && (
          <div className="alert row" style={{ justifyContent: "space-between" }}>
            <span>{statusMsg}</span>
            <button className="btn secondary" onClick={() => setStatusMsg("")}>Dismiss</button>
          </div>
        )}

        <section hidden={tab !== "dashboard"}>
          <DashboardPanel
            dashboard={dashboard}
            loading={loading}
            onLoadSamples={handleLoadSamples}
            onNavigate={setTab}
          />
        </section>
        <section hidden={tab !== "documents"}>
          <DocumentsPanel
            documents={documents}
            loading={loading}
            onUpload={handleUpload}
            onLoadSamples={handleLoadSamples}
            onReindex={handleReindex}
            onDelete={handleDelete}
          />
        </section>
        <section hidden={tab !== "chat"}>
          <ChatPanel
            activeConversation={activeConversation}
            difficulty={difficulty}
            loading={loading}
            onConversationChange={setActiveConversation}
            onDifficultyChange={setDifficulty}
            onError={reportError}
            onLoadingChange={setLoading}
            onRefresh={refreshCore}
            strategy={strategy}
            onStrategyChange={setStrategy}
          />
        </section>
        <section hidden={tab !== "search"}>
          <SearchPanel onError={reportError} strategy={strategy} onStrategyChange={setStrategy} />
        </section>
        <section hidden={tab !== "learn"}>
          <LearnPanel
            active={tab === "learn"}
            difficulty={difficulty}
            onDifficultyChange={setDifficulty}
            onError={reportError}
            topic={topic}
            onTopicChange={setTopic}
          />
        </section>
        <section hidden={tab !== "quiz"}>
          <QuizPanel
            difficulty={difficulty}
            onDifficultyChange={setDifficulty}
            onError={reportError}
            onRefresh={refreshCore}
            topic={topic}
            onTopicChange={setTopic}
          />
        </section>
        <section hidden={tab !== "flashcards"}>
          <FlashcardsPanel
            active={tab === "flashcards"}
            difficulty={difficulty}
            onError={reportError}
            topic={topic}
            onTopicChange={setTopic}
          />
        </section>
        <section hidden={tab !== "compare"}>
          <ComparePanel documents={documents} onError={reportError} />
        </section>
        <section hidden={tab !== "evaluation"}>
          <EvaluationPanel onError={reportError} />
        </section>
        <section hidden={tab !== "settings"}>
          <SettingsPanel
            active={tab === "settings"}
            onError={reportError}
            onMessage={setStatusMsg}
          />
        </section>
      </main>
    </div>
  );
}
