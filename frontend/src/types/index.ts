export interface DocumentItem {
  id: string;
  filename: string;
  file_ext: string;
  file_size_bytes: number;
  status: "pending" | "processing" | "indexed" | "error" | string;
  extraction_status: string;
  indexing_status: string;
  page_count: number;
  chunk_count: number;
  error_message?: string;
  created_at: string;
}

export interface Citation {
  index: number;
  chunk_id?: string;
  document_id?: string;
  filename: string;
  page_number: number;
  section_title?: string;
  snippet: string;
  score?: number;
}

export interface AskResponse {
  answer: string;
  rewritten_query: string;
  citations: Citation[];
  confidence: number;
  insufficient_evidence: boolean;
  mode: string;
  model: string;
  retrieval_strategy: string;
  retrieval_latency_ms: number;
  generation_latency_ms: number;
  tokens_used: number;
}

export interface Conversation {
  id: string;
  title: string;
  selected_doc_ids: string[];
  messages?: Array<{
    id: string;
    role: "user" | "assistant";
    content: string;
    citations: Citation[];
    mode: string;
    created_at: string;
  }>;
}

export interface DashboardData {
  total_documents: number;
  indexed_documents: number;
  total_questions_asked: number;
  total_chunks: number;
  quiz_average_percent: number;
  quiz_attempts_count: number;
  flashcards_total: number;
  flashcards_mastered: number;
  flashcards_due: number;
  recent_activity: Array<{ id: string; action: string; details: string; created_at: string }>;
  materials: DocumentItem[];
}
