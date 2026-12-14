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
  const hasActiveIndexing = documents.some((document) => document.status === "pending" || document.status === "processing");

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

  useEffect(() => {
    if (!hasActiveIndexing) return;
    const timer = window.setInterval(() => {
      api.listDocuments().then((documentList) => {
        setDocuments(documentList);
        if (!documentList.some((document) => document.status === "pending" || document.status === "processing")) {
          api.dashboard().then(setDashboard).catch(reportError);
        }
      }).catch(reportError);
    }, 1200);
    return () => window.clearInterval(timer);
  }, [hasActiveIndexing]);

  async function handleLoadSamples() {
    setLoading(true);
    setStatusMsg("Loading sample documents...");
    try {
      const result = await api.loadSamples();
      setStatusMsg(
        `${result.loaded.length} sample document(s) queued for indexing; ${result.skipped.length} skipped.`,
      );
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
    setStatusMsg(`Uploading ${fileCount} file(s)...`);
    try {
      const result = await api.uploadDocuments(files);
      setStatusMsg(
        `${result.uploaded.length} file(s) accepted for background indexing; ${result.errors.length} upload(s) failed.` +
          (result.errors.length ? ` ${result.errors.map((item) => `${item.filename}: ${item.error}`).join(" ")}` : ""),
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
    setStatusMsg("Re-indexing queued; progress will update in the document list.");
    try {
      await api.reindexDocument(documentId);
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

  async function handleExportSummary(documentId: string) {
    try {
      await api.exportDocumentSummary(documentId);
      setStatusMsg("Evidence-backed document summary downloaded.");
    } catch (error) {
      reportError(error);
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
          <div className="alert row" role="status" aria-live="polite" style={{ justifyContent: "space-between" }}>
            <span>{statusMsg}</span>
            <button className="btn secondary" onClick={() => setStatusMsg("")}>Dismiss</button>
          </div>
        )}

        <section hidden={tab !== "dashboard"}>
          <DashboardPanel
            dashboard={dashboard}
            loading={loading}
            onLoadSamples={handleLoadSamples}
            onUpload={handleUpload}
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
            onExportSummary={handleExportSummary}
          />
        </section>
        <section hidden={tab !== "chat"}>
          <ChatPanel
            activeConversation={activeConversation}
            difficulty={difficulty}
            hasIndexedDocuments={documents.some((document) => document.status === "indexed")}
            loading={loading}
            onConversationChange={setActiveConversation}
            onDifficultyChange={setDifficulty}
            onError={reportError}
            onLoadingChange={setLoading}
            onNavigateToDocuments={() => setTab("documents")}
            onRefresh={refreshCore}
            strategy={strategy}
            onStrategyChange={setStrategy}
          />
        </section>
        <section hidden={tab !== "search"}>
          <SearchPanel
            hasIndexedDocuments={documents.some((document) => document.status === "indexed")}
            onNavigateToDocuments={() => setTab("documents")}
            onError={reportError}
            strategy={strategy}
            onStrategyChange={setStrategy}
          />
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
            onRefresh={refreshCore}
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
