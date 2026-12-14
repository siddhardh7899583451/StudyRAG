import React, { useEffect, useState } from "react";
import { api } from "./services/api";
import type { AskResponse, Citation, Conversation, DashboardData, DocumentItem } from "./types";

type Tab =
  | "dashboard"
  | "documents"
  | "chat"
  | "search"
  | "learn"
  | "quiz"
  | "flashcards"
  | "compare"
  | "evaluation"
  | "settings";

export default function App() {
  const [tab, setTab] = useState<Tab>("dashboard");
  const [statusMsg, setStatusMsg] = useState<string>("");
  const [loading, setLoading] = useState<boolean>(false);

  const [dash, setDash] = useState<DashboardData | null>(null);
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [convs, setConvs] = useState<Conversation[]>([]);
  const [activeConv, setActiveConv] = useState<Conversation | null>(null);

  // Chat state
  const [query, setQuery] = useState("");
  const [strategy, setStrategy] = useState("hybrid_rerank");
  const [difficulty, setDifficulty] = useState("beginner");
  const [citations, setCitations] = useState<Citation[]>([]);
  const [lastMeta, setLastMeta] = useState<Partial<AskResponse> | null>(null);

  // Search state
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<Array<Record<string, unknown>>>([]);

  // Beginner & Topics state
  const [topicInput, setTopicInput] = useState("Bias-Variance Tradeoff");
  const [explainResult, setExplainResult] = useState<Record<string, unknown> | null>(null);
  const [topicsList, setTopicsList] = useState<Array<Record<string, unknown>>>([]);

  // Quiz & Exam state
  const [quizData, setQuizData] = useState<Record<string, unknown> | null>(null);
  const [quizAnswers, setQuizAnswers] = useState<Record<string, string>>({});
  const [quizScore, setQuizScore] = useState<Record<string, unknown> | null>(null);
  const [examData, setExamData] = useState<Record<string, unknown> | null>(null);
  const [examAnswers, setExamAnswers] = useState<Record<string, string>>({});
  const [examGrade, setExamGrade] = useState<Record<string, unknown> | null>(null);

  // Flashcards state
  const [cards, setCards] = useState<Array<Record<string, unknown>>>([]);
  const [flippedId, setFlippedId] = useState<string | null>(null);

  // Compare state
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [compareResult, setCompareResult] = useState<Record<string, unknown> | null>(null);

  // Evaluation & Settings
  const [evalReport, setEvalReport] = useState<Record<string, unknown> | null>(null);
  const [settingsData, setSettingsData] = useState<Record<string, unknown>>({});
  const [healthData, setHealthData] = useState<Record<string, unknown>>({});

  async function refreshCore() {
    try {
      const [d, docList, convList] = await Promise.all([
        api.dashboard(),
        api.listDocuments(),
        api.listConversations(),
      ]);
      setDash(d);
      setDocs(docList);
      setConvs(convList);
      if (convList.length > 0 && !activeConv) {
        const full = await api.getConversation(convList[0].id);
        setActiveConv(full);
      }
    } catch (e) {
      setStatusMsg((e as Error).message);
    }
  }

  useEffect(() => {
    refreshCore();
  }, []);

  async function handleLoadSamples() {
    setLoading(true);
    try {
      const res = await api.loadSamples();
      setStatusMsg(`Loaded ${res.loaded.length} sample study documents.`);
      await refreshCore();
    } catch (e) {
      setStatusMsg((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  async function handleUpload(e: React.ChangeEvent<HTMLInputElement>) {
    if (!e.target.files?.length) return;
    setLoading(true);
    try {
      const res = await api.uploadDocuments(e.target.files);
      setStatusMsg(`Uploaded ${res.uploaded.length} file(s). Errors: ${res.errors.length}`);
      await refreshCore();
    } catch (err) {
      setStatusMsg((err as Error).message);
    } finally {
      setLoading(false);
    }
  }

  async function handleAsk() {
    if (!query.trim()) return;
    setLoading(true);
    try {
      let convId = activeConv?.id;
      if (!convId) {
        const created = await api.createConversation("Study Session");
        convId = created.id;
      }
      const res = await api.ask({
        query,
        conversation_id: convId,
        strategy,
        difficulty_level: difficulty,
      });
      setCitations(res.citations);
      setLastMeta(res);
      setQuery("");
      const updated = await api.getConversation(convId);
      setActiveConv(updated);
      await refreshCore();
    } catch (e) {
      setStatusMsg((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  async function handleLoadSettings() {
    try {
      const [settings, health] = await Promise.all([api.getSettings(), api.health()]);
      setSettingsData(settings);
      setHealthData(health);
    } catch (e) {
      setStatusMsg((e as Error).message);
    }
  }

  async function handleSaveSettings() {
    const retrievalTopK = Number(settingsData.retrieval_top_k);
    if (!Number.isInteger(retrievalTopK) || retrievalTopK < 1 || retrievalTopK > 20) {
      setStatusMsg("Retrieval top K must be an integer between 1 and 20.");
      return;
    }

    setLoading(true);
    try {
      const updated = await api.updateSettings({
        ollama_model: String(settingsData.ollama_model ?? ""),
        ollama_base_url: String(settingsData.ollama_base_url ?? ""),
        enable_reranker: Boolean(settingsData.enable_reranker),
        enable_context_compression: Boolean(settingsData.enable_context_compression),
        retrieval_top_k: retrievalTopK,
      });
      setSettingsData(updated);
      setStatusMsg("Settings saved.");
    } catch (e) {
      setStatusMsg((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  const navItems: Array<[Tab, string]> = [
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

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand">StudyRAG</div>
        {navItems.map(([key, label]) => (
          <button
            key={key}
            className={`nav-btn ${tab === key ? "active" : ""}`}
            onClick={() => {
              setTab(key);
              if (key === "learn") api.topics().then(setTopicsList).catch(() => {});
              if (key === "flashcards") api.listFlashcards().then(setCards).catch(() => {});
              if (key === "settings") handleLoadSettings();
            }}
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

        {tab === "dashboard" && (
          <>
            <h2>Learning Dashboard</h2>
            <div className="grid-4">
              <div className="card"><div className="stat-val">{dash?.total_documents ?? 0}</div><div className="stat-label">Total Documents</div></div>
              <div className="card"><div className="stat-val">{dash?.indexed_documents ?? 0}</div><div className="stat-label">Indexed Documents</div></div>
              <div className="card"><div className="stat-val">{dash?.total_questions_asked ?? 0}</div><div className="stat-label">Questions Asked</div></div>
              <div className="card"><div className="stat-val">{dash?.quiz_average_percent ?? 0}%</div><div className="stat-label">Quiz Avg ({dash?.quiz_attempts_count ?? 0} attempts)</div></div>
            </div>
            <div className="card row">
              <button className="btn" onClick={handleLoadSamples} disabled={loading}>Load Built-in Sample Docs</button>
              <button className="btn secondary" onClick={() => setTab("chat")}>Ask a Question</button>
              <button className="btn secondary" onClick={() => setTab("quiz")}>Generate Quiz</button>
              <button className="btn secondary" onClick={() => setTab("evaluation")}>Run Benchmark</button>
            </div>
            <div className="grid-2">
              <div className="card">
                <h3>Available Study Materials</h3>
                {!dash?.materials?.length ? <p style={{ color: "var(--muted)" }}>No documents uploaded yet.</p> : (
                  <ul>{dash.materials.map((m) => <li key={m.id}>{m.filename} — <span className="badge ok">{m.status}</span> ({m.chunk_count} chunks)</li>)}</ul>
                )}
              </div>
              <div className="card">
                <h3>Recent Activity</h3>
                {!dash?.recent_activity?.length ? <p style={{ color: "var(--muted)" }}>No activity recorded yet.</p> : (
                  <ul>{dash.recent_activity.map((a) => <li key={a.id}><strong>{a.action}</strong>: {a.details}</li>)}</ul>
                )}
              </div>
            </div>
          </>
        )}

        {tab === "documents" && (
          <>
            <h2>Document Library</h2>
            <div className="card row">
              <input type="file" multiple accept=".pdf,.docx,.txt,.csv,.pptx" onChange={handleUpload} />
              <button className="btn secondary" onClick={handleLoadSamples} disabled={loading}>Load Samples</button>
            </div>
            <div className="card">
              <table>
                <thead><tr><th>Filename</th><th>Status</th><th>Pages</th><th>Chunks</th><th>Actions</th></tr></thead>
                <tbody>
                  {docs.map((d) => (
                    <tr key={d.id}>
                      <td>{d.filename}</td>
                      <td><span className={`badge ${d.status === "indexed" ? "ok" : "warn"}`}>{d.status}</span></td>
                      <td>{d.page_count}</td>
                      <td>{d.chunk_count}</td>
                      <td className="row">
                        <button className="btn secondary" onClick={async () => { await api.reindexDocument(d.id); refreshCore(); }}>Re-index</button>
                        <button className="btn danger" onClick={async () => { await api.deleteDocument(d.id); refreshCore(); }}>Delete</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}

        {tab === "chat" && (
          <div className="chat-shell">
            <div>
              <div className="card row">
                <select value={strategy} onChange={(e) => setStrategy(e.target.value)} style={{ width: 180 }}>
                  <option value="hybrid_rerank">Hybrid + Rerank</option>
                  <option value="hybrid">Hybrid (RRF)</option>
                  <option value="vector">Vector Only</option>
                  <option value="bm25">BM25 Keyword</option>
                </select>
                <select value={difficulty} onChange={(e) => setDifficulty(e.target.value)} style={{ width: 180 }}>
                  <option value="absolute_beginner">Absolute Beginner</option>
                  <option value="beginner">Beginner</option>
                  <option value="intermediate">Intermediate</option>
                  <option value="advanced">Advanced</option>
                </select>
                <button className="btn secondary" onClick={async () => { const c = await api.createConversation("New Session"); setActiveConv(c); refreshCore(); }}>New Chat</button>
                {activeConv && <button className="btn secondary" onClick={async () => { const c = await api.clearConversation(activeConv.id); setActiveConv(c); }}>Clear</button>}
              </div>

              <div className="card" style={{ minHeight: 340 }}>
                {(activeConv?.messages || []).length === 0 && <p style={{ color: "var(--muted)" }}>Ask a question grounded in your uploaded study materials.</p>}
                {(activeConv?.messages || []).map((m) => (
                  <div key={m.id} style={{ marginBottom: 14, padding: 10, borderRadius: 8, background: m.role === "user" ? "#0f172a" : "#273449" }}>
                    <strong>{m.role === "user" ? "You" : `StudyRAG (${m.mode})`}</strong>
                    <div style={{ whiteSpace: "pre-wrap", marginTop: 6 }}>{m.content}</div>
                  </div>
                ))}
              </div>

              <div className="card row">
                <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Ask a question from your documents..." onKeyDown={(e) => e.key === "Enter" && handleAsk()} />
                <button className="btn" onClick={handleAsk} disabled={loading}>{loading ? "Thinking..." : "Ask"}</button>
              </div>
            </div>

            <div className="card">
              <h3>Evidence & Citations</h3>
              {lastMeta && (
                <p style={{ fontSize: "0.82rem", color: "var(--muted)" }}>
                  Confidence: <strong>{lastMeta.confidence}</strong> | Mode: <strong>{lastMeta.mode}</strong> | {lastMeta.retrieval_latency_ms} ms
                </p>
              )}
              {citations.length === 0 ? <p style={{ color: "var(--muted)" }}>Citations appear here after asking a question.</p> : citations.map((c) => (
                <div className="citation-item" key={c.index}>
                  <strong>[Source {c.index}] {c.filename} (Page {c.page_number})</strong>
                  <p style={{ margin: "6px 0 0", color: "var(--muted)" }}>{c.snippet}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {tab === "search" && (
          <>
            <h2>Semantic & Hybrid Search</h2>
            <div className="card row">
              <input value={searchQuery} onChange={(e) => setSearchQuery(e.target.value)} placeholder="Search concepts across all documents..." />
              <button className="btn" onClick={async () => { const r = await api.search({ query: searchQuery, strategy }); setSearchResults(r.results); }}>Search</button>
            </div>
            {searchResults.map((r, i) => (
              <div className="card" key={i}>
                <span className="badge">{String((r.metadata as Record<string, unknown>)?.filename || "Doc")} — Page {String((r.metadata as Record<string, unknown>)?.page_number || 1)}</span>
                <p>{String(r.content)}</p>
              </div>
            ))}
          </>
        )}

        {tab === "learn" && (
          <>
            <h2>Beginner Learning Mode & Topic Intelligence</h2>
            <div className="card row">
              <input value={topicInput} onChange={(e) => setTopicInput(e.target.value)} placeholder="Topic to explain..." />
              <select value={difficulty} onChange={(e) => setDifficulty(e.target.value)} style={{ width: 200 }}>
                <option value="absolute_beginner">Absolute Beginner</option>
                <option value="beginner">Beginner</option>
                <option value="intermediate">Intermediate</option>
                <option value="advanced">Advanced</option>
              </select>
              <button className="btn" onClick={async () => setExplainResult(await api.explain(topicInput, difficulty))}>Explain</button>
            </div>
            {explainResult && (
              <div className="card">
                <h3>{String(explainResult.topic)} ({String(explainResult.level)})</h3>
                <p><strong>Analogy:</strong> {String(explainResult.analogy)}</p>
                <p><strong>Definition:</strong> {String(explainResult.technical_definition)}</p>
                <pre style={{ background: "#0f172a", padding: 12, borderRadius: 8 }}>{String(explainResult.mermaid_diagram || "")}</pre>
              </div>
            )}
            <div className="card">
              <h3>Auto-Identified Topics</h3>
              {topicsList.map((t, idx) => (
                <div key={idx} style={{ marginBottom: 10 }}>
                  <strong>{String(t.topic)}</strong> ({String(t.chunk_count)} chunks) — {String(t.description)}
                </div>
              ))}
            </div>
          </>
        )}

        {tab === "quiz" && (
          <>
            <h2>Quiz Generator & Mock Examination</h2>
            <div className="card row">
              <input value={topicInput} onChange={(e) => setTopicInput(e.target.value)} />
              <button className="btn" onClick={async () => { setQuizScore(null); setQuizAnswers({}); setQuizData(await api.generateQuiz(topicInput, difficulty, 4)); }}>Generate MCQ Quiz</button>
              <button className="btn secondary" onClick={async () => { setExamGrade(null); setExamAnswers({}); setExamData(await api.generateExam(`Mock Exam: ${topicInput}`, topicInput)); }}>Generate Mock Exam</button>
            </div>
            {quizData && Array.isArray(quizData.questions) && (
              <div className="card">
                <h3>MCQ Quiz</h3>
                {(quizData.questions as Array<Record<string, unknown>>).map((q, idx) => (
                  <div key={String(q.id)} style={{ marginBottom: 14 }}>
                    <p><strong>Q{idx + 1}. {String(q.question)}</strong> <span className="badge">{String(q.source_citation)}</span></p>
                    {(q.choices as string[]).map((c) => (
                      <label key={c} style={{ display: "block", marginBottom: 4 }}>
                        <input type="radio" style={{ width: "auto", marginRight: 8 }} name={String(q.id)} checked={quizAnswers[String(q.id)] === c} onChange={() => setQuizAnswers({ ...quizAnswers, [String(q.id)]: c })} />
                        {c}
                      </label>
                    ))}
                  </div>
                ))}
                <button className="btn" onClick={async () => {
                  const ans = (quizData.questions as Array<Record<string, unknown>>).map((q) => ({
                    selected: quizAnswers[String(q.id)] || "",
                    correct_answer: String(q.correct_answer),
                  }));
                  setQuizScore(await api.submitQuiz(topicInput, difficulty, ans));
                  refreshCore();
                }}>Submit Quiz</button>
                {quizScore && <p className="alert">Score: {String(quizScore.score)} / {String(quizScore.total_questions)}</p>}
              </div>
            )}
            {examData && Array.isArray(examData.questions) && (
              <div className="card">
                <h3>{String(examData.title)} (Total: {String(examData.total_marks)} marks)</h3>
                {(examData.questions as Array<Record<string, unknown>>).map((q, i) => (
                  <div key={String(q.id)} style={{ marginBottom: 12 }}>
                    <p><strong>Q{i + 1} [{String(q.marks)}m]:</strong> {String(q.question)}</p>
                    <input value={examAnswers[String(q.id)] || ""} onChange={(e) => setExamAnswers({ ...examAnswers, [String(q.id)]: e.target.value })} placeholder="Your answer..." />
                  </div>
                ))}
                <button className="btn" onClick={async () => setExamGrade(await api.submitExam(String(examData.id), examAnswers))}>Submit Mock Exam</button>
                {examGrade && <p className="alert">Result: {String(examGrade.obtained_marks)} / {String(examGrade.total_marks)} ({String(examGrade.percentage)}%)</p>}
              </div>
            )}
          </>
        )}

        {tab === "flashcards" && (
          <>
            <h2>Flashcards</h2>
            <div className="card row">
              <input value={topicInput} onChange={(e) => setTopicInput(e.target.value)} />
              <button className="btn" onClick={async () => { await api.generateFlashcards(topicInput, difficulty, 4); setCards(await api.listFlashcards()); }}>Generate Flashcards</button>
            </div>
            <div className="grid-2">
              {cards.map((c) => (
                <div className="card" key={String(c.id)}>
                  <span className="badge">{String(c.review_status)}</span>
                  <p><strong>{flippedId === String(c.id) ? "Answer:" : "Question:"}</strong> {flippedId === String(c.id) ? String(c.back) : String(c.front)}</p>
                  <p style={{ fontSize: "0.78rem", color: "var(--muted)" }}>Source: {String(c.source_citation)}</p>
                  <div className="row">
                    <button className="btn secondary" onClick={() => setFlippedId(flippedId === String(c.id) ? null : String(c.id))}>Flip</button>
                    <button className="btn" onClick={async () => { await api.reviewFlashcard(String(c.id), true); setCards(await api.listFlashcards()); }}>Got It</button>
                    <button className="btn danger" onClick={async () => { await api.reviewFlashcard(String(c.id), false); setCards(await api.listFlashcards()); }}>Review Again</button>
                  </div>
                </div>
              ))}
            </div>
          </>
        )}

        {tab === "compare" && (
          <>
            <h2>Document Comparison</h2>
            <div className="card">
              <p>Select 2 or more documents to compare concepts and differences:</p>
              {docs.map((d) => (
                <label key={d.id} style={{ display: "block", marginBottom: 6 }}>
                  <input type="checkbox" style={{ width: "auto", marginRight: 8 }} checked={compareIds.includes(d.id)} onChange={(e) => setCompareIds(e.target.checked ? [...compareIds, d.id] : compareIds.filter((x) => x !== d.id))} />
                  {d.filename}
                </label>
              ))}
              <button className="btn" disabled={compareIds.length < 2} onClick={async () => setCompareResult(await api.compareDocuments(compareIds))}>Compare Selected</button>
            </div>
            {compareResult && (
              <div className="card">
                <p><strong>Common Concepts:</strong> {(compareResult.common_concepts as string[]).join(", ")}</p>
                <pre style={{ whiteSpace: "pre-wrap", fontSize: "0.84rem" }}>{JSON.stringify(compareResult, null, 2)}</pre>
              </div>
            )}
          </>
        )}

        {tab === "evaluation" && (
          <>
            <h2>RAG Evaluation Benchmark</h2>
            <div className="card row">
              <button className="btn" onClick={async () => setEvalReport(await api.runEvaluation(100))}>Run 100-Item Benchmark</button>
            </div>
            {evalReport && Array.isArray(evalReport.strategies) && (
              <div className="card">
                <table>
                  <thead><tr><th>Strategy</th><th>Hit Rate</th><th>MRR</th><th>nDCG</th><th>Precision</th><th>Recall</th><th>Latency (ms)</th></tr></thead>
                  <tbody>
                    {(evalReport.strategies as Array<Record<string, unknown>>).map((s) => (
                      <tr key={String(s.strategy)}>
                        <td><strong>{String(s.strategy)}</strong></td>
                        <td>{String(s.hit_rate)}</td>
                        <td>{String(s.mrr)}</td>
                        <td>{String(s.ndcg)}</td>
                        <td>{String(s.context_precision)}</td>
                        <td>{String(s.context_recall)}</td>
                        <td>{String(s.avg_retrieval_latency_ms)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </>
        )}

        {tab === "settings" && (
          <>
            <h2>System Settings & Health</h2>
            <div className="card">
              <label>
                Ollama model
                <input
                  value={String(settingsData.ollama_model ?? "")}
                  onChange={(e) => setSettingsData({ ...settingsData, ollama_model: e.target.value })}
                />
              </label>
              <label>
                Ollama base URL
                <input
                  value={String(settingsData.ollama_base_url ?? "")}
                  onChange={(e) => setSettingsData({ ...settingsData, ollama_base_url: e.target.value })}
                />
              </label>
              <label>
                Retrieval top K (1-20)
                <input
                  type="number"
                  min={1}
                  max={20}
                  value={String(settingsData.retrieval_top_k ?? 5)}
                  onChange={(e) => setSettingsData({ ...settingsData, retrieval_top_k: Number(e.target.value) })}
                />
              </label>
              <label>
                <input
                  type="checkbox"
                  checked={Boolean(settingsData.enable_reranker)}
                  onChange={(e) => setSettingsData({ ...settingsData, enable_reranker: e.target.checked })}
                />
                Enable reranker
              </label>
              <label>
                <input
                  type="checkbox"
                  checked={Boolean(settingsData.enable_context_compression)}
                  onChange={(e) => setSettingsData({ ...settingsData, enable_context_compression: e.target.checked })}
                />
                Enable context compression
              </label>
              <button className="btn" onClick={handleSaveSettings} disabled={loading}>
                Save settings
              </button>
              <pre style={{ whiteSpace: "pre-wrap" }}>{JSON.stringify({ health: healthData, settings: settingsData }, null, 2)}</pre>
            </div>
          </>
        )}
      </main>
    </div>
  );
}
