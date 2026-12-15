import type { AskResponse, Conversation, DashboardData, DocumentItem } from "../types";

const BASE = import.meta.env.VITE_API_URL || "";

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers || {}),
    },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Request failed");
  }
  return res.json();
}

async function downloadFile(path: string, filename: string): Promise<void> {
  const res = await fetch(`${BASE}${path}`);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Download failed");
  }
  const url = URL.createObjectURL(await res.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export const api = {
  health: () => req<Record<string, unknown>>("/health"),
  dashboard: () => req<DashboardData>("/api/dashboard"),
  listDocuments: () => req<DocumentItem[]>("/api/documents"),
  loadSamples: () => req<{ loaded: DocumentItem[]; skipped: unknown[] }>("/api/documents/load-samples", { method: "POST" }),
  uploadDocuments: (files: FileList, chunkStrategy = "recursive") => {
    const form = new FormData();
    Array.from(files).forEach((f) => form.append("files", f));
    form.append("chunk_strategy", chunkStrategy);
    return req<{ uploaded: DocumentItem[]; errors: Array<{ filename: string; error: string }> }>("/api/documents/upload", {
      method: "POST",
      body: form,
    });
  },
  deleteDocument: (id: string) => req(`/api/documents/${id}`, { method: "DELETE" }),
  reindexDocument: (id: string, strategy = "recursive") =>
    req<DocumentItem>(`/api/documents/${id}/reindex?chunk_strategy=${strategy}`, { method: "POST" }),
  summarizeDocument: (id: string) => req<Record<string, unknown>>(`/api/documents/${id}/summarize`),
  exportDocumentSummary: (id: string) => downloadFile(`/api/documents/${id}/summary/export`, `studyrag-${id}-summary.md`),
  ask: (payload: { query: string; conversation_id?: string; doc_ids?: string[]; strategy?: string; difficulty_level?: string }) =>
    req<AskResponse>("/api/rag/ask", { method: "POST", body: JSON.stringify(payload) }),
  search: (payload: { query: string; strategy?: string; top_k?: number }) =>
    req<{ results: Array<{ id: string; content: string; metadata: Record<string, unknown>; score?: number; rrf_score?: number }>; latency_ms: number; strategy: string }>(
      "/api/rag/search",
      { method: "POST", body: JSON.stringify(payload) }
    ),
  explain: (topic: string, level: string) =>
    req<Record<string, unknown>>("/api/learning/explain", { method: "POST", body: JSON.stringify({ topic, level }) }),
  topics: () => req<Array<Record<string, unknown>>>("/api/learning/topics"),
  generateQuiz: (topic: string, difficulty: string, numQuestions = 5) =>
    req<Record<string, unknown>>("/api/learning/quiz/generate", {
      method: "POST",
      body: JSON.stringify({ topic, difficulty, num_questions: numQuestions }),
    }),
  submitQuiz: (topic: string, difficulty: string, answers: Array<{ selected: string; correct_answer: string }>) =>
    req<Record<string, unknown>>("/api/learning/quiz/submit", {
      method: "POST",
      body: JSON.stringify({ topic, difficulty, answers }),
    }),
  exportQuizHistory: () => downloadFile("/api/learning/quiz/history/export", "studyrag-quiz-results.csv"),
  generateExam: (title: string, topic: string) =>
    req<Record<string, unknown>>("/api/learning/exam/generate", {
      method: "POST",
      body: JSON.stringify({ title, topic, mcq_count: 3, short_count: 2, long_count: 1 }),
    }),
  submitExam: (examId: string, answers: Record<string, string>) =>
    req<Record<string, unknown>>(`/api/learning/exam/${examId}/submit`, { method: "POST", body: JSON.stringify({ answers }) }),
  exportExamResults: (examId: string) => downloadFile(`/api/learning/exam/${examId}/export`, `studyrag-exam-${examId}.csv`),
  generateFlashcards: (topic: string, difficulty: string, count = 5) =>
    req<Array<Record<string, unknown>>>("/api/learning/flashcards/generate", {
      method: "POST",
      body: JSON.stringify({ topic, difficulty, count }),
    }),
  listFlashcards: (dueOnly = false) =>
    req<Array<Record<string, unknown>>>(`/api/learning/flashcards?due_only=${dueOnly}`),
  flashcardStats: () => req<{ total: number; mastered: number; due: number }>("/api/learning/flashcards/stats"),
  exportFlashcards: () => downloadFile("/api/learning/flashcards/export", "studyrag-flashcards.csv"),
  exportFlashcardsAnki: () => downloadFile("/api/learning/flashcards/export/anki", "studyrag-flashcards-anki.txt"),
  reviewFlashcard: (id: string, correct: boolean) =>
    req<Record<string, unknown>>(`/api/learning/flashcards/${id}/review`, { method: "POST", body: JSON.stringify({ correct }) }),
  compareDocuments: (docIds: string[]) =>
    req<Record<string, unknown>>("/api/learning/compare", { method: "POST", body: JSON.stringify({ doc_ids: docIds }) }),
  listConversations: () => req<Conversation[]>("/api/conversations"),
  createConversation: (title: string) =>
    req<Conversation>("/api/conversations", { method: "POST", body: JSON.stringify({ title }) }),
  getConversation: (id: string) => req<Conversation>(`/api/conversations/${id}`),
  clearConversation: (id: string) => req<Conversation>(`/api/conversations/${id}/clear`, { method: "POST" }),
  runEvaluation: (maxItems = 100) =>
    req<Record<string, unknown>>("/api/evaluation/run", { method: "POST", body: JSON.stringify({ top_k: 5, max_items: maxItems }) }),
  localModels: () => req<Record<string, unknown>>("/api/llm/models"),
  getSettings: () => req<Record<string, unknown>>("/api/settings"),
  updateSettings: (payload: Record<string, unknown>) =>
    req<Record<string, unknown>>("/api/settings", { method: "PUT", body: JSON.stringify(payload) }),
};
