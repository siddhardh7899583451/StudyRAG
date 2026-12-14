"""SQLite persistence layer with parameterized queries (zero-dependency & SQLAlchemy-ready schema)."""
from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    file_ext TEXT NOT NULL,
    file_hash TEXT NOT NULL,
    file_size_bytes INTEGER NOT NULL,
    storage_path TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    extraction_status TEXT NOT NULL DEFAULT 'pending',
    indexing_status TEXT NOT NULL DEFAULT 'pending',
    page_count INTEGER NOT NULL DEFAULT 0,
    chunk_count INTEGER NOT NULL DEFAULT 0,
    error_message TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chunks (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    parent_id TEXT,
    chunk_index INTEGER NOT NULL,
    page_number INTEGER NOT NULL DEFAULT 1,
    section_title TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL,
    char_count INTEGER NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON chunks(document_id);

CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    selected_doc_ids_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    citations_json TEXT NOT NULL DEFAULT '[]',
    mode TEXT NOT NULL DEFAULT 'rag',
    created_at TEXT NOT NULL,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS flashcards (
    id TEXT PRIMARY KEY,
    document_id TEXT,
    topic TEXT NOT NULL,
    difficulty TEXT NOT NULL DEFAULT 'beginner',
    front TEXT NOT NULL,
    back TEXT NOT NULL,
    source_citation TEXT NOT NULL DEFAULT '',
    review_status TEXT NOT NULL DEFAULT 'new',
    correct_count INTEGER NOT NULL DEFAULT 0,
    incorrect_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS quiz_attempts (
    id TEXT PRIMARY KEY,
    topic TEXT NOT NULL,
    difficulty TEXT NOT NULL,
    total_questions INTEGER NOT NULL,
    score INTEGER NOT NULL,
    details_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS mock_exams (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    topic TEXT NOT NULL,
    total_marks INTEGER NOT NULL,
    obtained_marks INTEGER,
    questions_json TEXT NOT NULL,
    answers_json TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'generated',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS evaluation_runs (
    id TEXT PRIMARY KEY,
    strategy TEXT NOT NULL,
    dataset_size INTEGER NOT NULL,
    metrics_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS activity_logs (
    id TEXT PRIMARY KEY,
    action TEXT NOT NULL,
    details TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_id() -> str:
    return str(uuid.uuid4())


class Database:
    """Thread-safe SQLite repository manager."""

    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.init_schema()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON;")
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA_SQL)

    def log_activity(self, action: str, details: str) -> None:
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO activity_logs (id, action, details, created_at) VALUES (?, ?, ?, ?)",
                (new_id(), action, details, utc_now()),
            )

    def get_recent_activity(self, limit: int = 12) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT id, action, details, created_at FROM activity_logs ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    # --- Documents ---
    def create_document(
        self,
        doc_id: str,
        filename: str,
        file_ext: str,
        file_hash: str,
        file_size_bytes: int,
        storage_path: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO documents (
                    id, filename, file_ext, file_hash, file_size_bytes, storage_path,
                    status, extraction_status, indexing_status, page_count, chunk_count,
                    metadata_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, 'pending', 'pending', 'pending', 0, 0, ?, ?, ?)
                """,
                (
                    doc_id,
                    filename,
                    file_ext,
                    file_hash,
                    file_size_bytes,
                    storage_path,
                    json.dumps(metadata or {}),
                    now,
                    now,
                ),
            )
        return self.get_document(doc_id)  # type: ignore[return-value]

    def find_document_by_hash(self, file_hash: str) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM documents WHERE file_hash = ?", (file_hash,)).fetchone()
            return self._row_to_doc(row) if row else None

    def get_document(self, doc_id: str) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
            return self._row_to_doc(row) if row else None

    def list_documents(self) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM documents ORDER BY created_at DESC").fetchall()
            return [self._row_to_doc(r) for r in rows]

    def update_document_status(
        self,
        doc_id: str,
        *,
        status: Optional[str] = None,
        extraction_status: Optional[str] = None,
        indexing_status: Optional[str] = None,
        page_count: Optional[int] = None,
        chunk_count: Optional[int] = None,
        error_message: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        fields = ["updated_at = ?"]
        values: List[Any] = [utc_now()]
        if status is not None:
            fields.append("status = ?")
            values.append(status)
        if extraction_status is not None:
            fields.append("extraction_status = ?")
            values.append(extraction_status)
        if indexing_status is not None:
            fields.append("indexing_status = ?")
            values.append(indexing_status)
        if page_count is not None:
            fields.append("page_count = ?")
            values.append(page_count)
        if chunk_count is not None:
            fields.append("chunk_count = ?")
            values.append(chunk_count)
        if error_message is not None:
            fields.append("error_message = ?")
            values.append(error_message)
        if metadata is not None:
            fields.append("metadata_json = ?")
            values.append(json.dumps(metadata))
        values.append(doc_id)
        with self.connect() as conn:
            conn.execute(f"UPDATE documents SET {', '.join(fields)} WHERE id = ?", values)

    def delete_document(self, doc_id: str) -> bool:
        with self.connect() as conn:
            cur = conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
            return cur.rowcount > 0

    def _row_to_doc(self, row: sqlite3.Row) -> Dict[str, Any]:
        d = dict(row)
        d["metadata"] = json.loads(d.pop("metadata_json", "{}") or "{}")
        return d

    # --- Chunks ---
    def save_chunks(self, document_id: str, chunks: List[Dict[str, Any]]) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM chunks WHERE document_id = ?", (document_id,))
            conn.executemany(
                """
                INSERT INTO chunks (
                    id, document_id, parent_id, chunk_index, page_number,
                    section_title, content, char_count, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        c["id"],
                        document_id,
                        c.get("parent_id"),
                        c["chunk_index"],
                        c.get("page_number", 1),
                        c.get("section_title", ""),
                        c["content"],
                        len(c["content"]),
                        json.dumps(c.get("metadata", {})),
                    )
                    for c in chunks
                ],
            )

    def get_chunks_for_document(self, document_id: str) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM chunks WHERE document_id = ? ORDER BY chunk_index ASC",
                (document_id,),
            ).fetchall()
            return [self._row_to_chunk(r) for r in rows]

    def get_all_chunks(self, doc_ids: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            if doc_ids:
                placeholders = ",".join("?" for _ in doc_ids)
                rows = conn.execute(
                    f"SELECT c.*, d.filename FROM chunks c JOIN documents d ON c.document_id = d.id WHERE c.document_id IN ({placeholders})",
                    doc_ids,
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT c.*, d.filename FROM chunks c JOIN documents d ON c.document_id = d.id"
                ).fetchall()
            return [self._row_to_chunk(r) for r in rows]

    def _row_to_chunk(self, row: sqlite3.Row) -> Dict[str, Any]:
        c = dict(row)
        c["metadata"] = json.loads(c.pop("metadata_json", "{}") or "{}")
        return c

    # --- Conversations & Messages ---
    def create_conversation(self, title: str, selected_doc_ids: Optional[List[str]] = None) -> Dict[str, Any]:
        cid = new_id()
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO conversations (id, title, selected_doc_ids_json, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (cid, title, json.dumps(selected_doc_ids or []), now, now),
            )
        return self.get_conversation(cid)  # type: ignore[return-value]

    def get_conversation(self, conversation_id: str) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM conversations WHERE id = ?", (conversation_id,)).fetchone()
            if not row:
                return None
            conv = dict(row)
            conv["selected_doc_ids"] = json.loads(conv.pop("selected_doc_ids_json", "[]") or "[]")
            msgs = conn.execute(
                "SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at ASC",
                (conversation_id,),
            ).fetchall()
            conv["messages"] = [
                {**dict(m), "citations": json.loads(m["citations_json"] or "[]")}
                for m in msgs
            ]
            return conv

    def list_conversations(self) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM conversations ORDER BY updated_at DESC").fetchall()
            result = []
            for row in rows:
                d = dict(row)
                d["selected_doc_ids"] = json.loads(d.pop("selected_doc_ids_json", "[]") or "[]")
                result.append(d)
            return result

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        citations: Optional[List[Dict[str, Any]]] = None,
        mode: str = "rag",
    ) -> Dict[str, Any]:
        mid = new_id()
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO messages (id, conversation_id, role, content, citations_json, mode, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (mid, conversation_id, role, content, json.dumps(citations or []), mode, now),
            )
            conn.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (now, conversation_id))
        return {"id": mid, "conversation_id": conversation_id, "role": role, "content": content, "citations": citations or [], "mode": mode, "created_at": now}

    def update_conversation_docs(self, conversation_id: str, doc_ids: List[str]) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE conversations SET selected_doc_ids_json = ?, updated_at = ? WHERE id = ?",
                (json.dumps(doc_ids), utc_now(), conversation_id),
            )

    def clear_conversation(self, conversation_id: str) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))
            conn.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (utc_now(), conversation_id))

    def delete_conversation(self, conversation_id: str) -> bool:
        with self.connect() as conn:
            cur = conn.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
            return cur.rowcount > 0

    def count_user_questions(self) -> int:
        with self.connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM activity_logs WHERE action = 'rag_question'").fetchone()
            return int(row["cnt"]) if row else 0

    def get_quiz_stats(self) -> Dict[str, Any]:
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT
                    COUNT(*) AS attempts,
                    AVG(100.0 * score / NULLIF(total_questions, 0)) AS average_percent
                FROM quiz_attempts
                """
            ).fetchone()
        return {
            "attempts": int(row["attempts"] or 0),
            "average_percent": round(float(row["average_percent"] or 0.0), 1),
        }

    # --- Flashcards, Quizzes, Exams, Evaluations ---
    def _ensure_flashcard_srs(self) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS flashcard_srs (
                    flashcard_id TEXT PRIMARY KEY,
                    ease_factor REAL NOT NULL DEFAULT 2.5,
                    interval_days INTEGER NOT NULL DEFAULT 0,
                    next_review_at TEXT NOT NULL,
                    last_reviewed_at TEXT,
                    repetitions INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY (flashcard_id) REFERENCES flashcards(id) ON DELETE CASCADE
                )
                """
            )
            conn.execute(
                """
                INSERT OR IGNORE INTO flashcard_srs (
                    flashcard_id, ease_factor, interval_days, next_review_at, repetitions
                )
                SELECT
                    id,
                    2.5,
                    CASE
                        WHEN review_status = 'mastered' THEN 16
                        WHEN correct_count >= 2 THEN 6
                        WHEN correct_count = 1 THEN 1
                        ELSE 0
                    END,
                    created_at,
                    CASE WHEN review_status = 'mastered' THEN 3 ELSE correct_count END
                FROM flashcards
                """
            )

    def save_flashcards(self, cards: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        self._ensure_flashcard_srs()
        now = utc_now()
        saved = []
        with self.connect() as conn:
            for card in cards:
                fid = card.get("id") or new_id()
                conn.execute(
                    """
                    INSERT INTO flashcards (
                        id, document_id, topic, difficulty, front, back,
                        source_citation, review_status, correct_count, incorrect_count, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 'new', 0, 0, ?)
                    """,
                    (
                        fid,
                        card.get("document_id"),
                        card.get("topic", "General"),
                        card.get("difficulty", "beginner"),
                        card["front"],
                        card["back"],
                        card.get("source_citation", ""),
                        now,
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO flashcard_srs (
                        flashcard_id, ease_factor, interval_days, next_review_at, repetitions
                    ) VALUES (?, 2.5, 0, ?, 0)
                    """,
                    (fid, now),
                )
                saved.append(
                    {
                        **card,
                        "id": fid,
                        "review_status": "new",
                        "correct_count": 0,
                        "incorrect_count": 0,
                        "ease_factor": 2.5,
                        "interval_days": 0,
                        "next_review_at": now,
                        "last_reviewed_at": None,
                        "repetitions": 0,
                        "created_at": now,
                    }
                )
        return saved

    def list_flashcards(
        self,
        topic: Optional[str] = None,
        difficulty: Optional[str] = None,
        due_only: bool = False,
    ) -> List[Dict[str, Any]]:
        self._ensure_flashcard_srs()
        query = "SELECT f.*, s.ease_factor, s.interval_days, s.next_review_at, s.last_reviewed_at, s.repetitions FROM flashcards f JOIN flashcard_srs s ON s.flashcard_id = f.id WHERE 1=1"
        params: List[Any] = []
        if topic:
            query += " AND LOWER(f.topic) LIKE ?"
            params.append(f"%{topic.lower()}%")
        if difficulty:
            query += " AND f.difficulty = ?"
            params.append(difficulty)
        if due_only:
            query += " AND s.next_review_at <= ?"
            params.append(utc_now())
        query += " ORDER BY f.created_at DESC"
        with self.connect() as conn:
            return [dict(r) for r in conn.execute(query, params).fetchall()]

    def flashcard_stats(self) -> Dict[str, int]:
        self._ensure_flashcard_srs()
        now = utc_now()
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT
                    COUNT(*) AS total,
                    SUM(CASE WHEN f.review_status = 'mastered' THEN 1 ELSE 0 END) AS mastered,
                    SUM(CASE WHEN s.next_review_at <= ? THEN 1 ELSE 0 END) AS due
                FROM flashcards f
                JOIN flashcard_srs s ON s.flashcard_id = f.id
                """,
                (now,),
            ).fetchone()
        return {
            "total": int(row["total"] or 0),
            "mastered": int(row["mastered"] or 0),
            "due": int(row["due"] or 0),
        }

    def review_flashcard(self, flashcard_id: str, correct: bool) -> Optional[Dict[str, Any]]:
        self._ensure_flashcard_srs()
        now = datetime.now(timezone.utc)
        quality = 5 if correct else 1
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT f.*, s.ease_factor, s.interval_days, s.repetitions
                FROM flashcards f
                JOIN flashcard_srs s ON s.flashcard_id = f.id
                WHERE f.id = ?
                """,
                (flashcard_id,),
            ).fetchone()
            if not row:
                return None

            ease_factor = max(
                1.3,
                float(row["ease_factor"])
                + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02)),
            )
            if correct:
                repetitions = int(row["repetitions"]) + 1
                previous_interval = int(row["interval_days"])
                interval_days = 1 if repetitions == 1 else 6 if repetitions == 2 else round(previous_interval * ease_factor)
                review_status = "mastered" if repetitions >= 3 else "learning"
                conn.execute("UPDATE flashcards SET correct_count = correct_count + 1, review_status = ? WHERE id = ?", (review_status, flashcard_id))
            else:
                repetitions = 0
                interval_days = 1
                review_status = "needs_review"
                conn.execute(
                    "UPDATE flashcards SET incorrect_count = incorrect_count + 1, review_status = ? WHERE id = ?",
                    (review_status, flashcard_id),
                )
            next_review_at = (now + timedelta(days=interval_days)).isoformat()
            conn.execute(
                """
                UPDATE flashcard_srs
                SET ease_factor = ?, interval_days = ?, next_review_at = ?, last_reviewed_at = ?, repetitions = ?
                WHERE flashcard_id = ?
                """,
                (ease_factor, interval_days, next_review_at, now.isoformat(), repetitions, flashcard_id),
            )
            updated = conn.execute(
                """
                SELECT f.*, s.ease_factor, s.interval_days, s.next_review_at, s.last_reviewed_at, s.repetitions
                FROM flashcards f
                JOIN flashcard_srs s ON s.flashcard_id = f.id
                WHERE f.id = ?
                """,
                (flashcard_id,),
            ).fetchone()
            return dict(updated) if updated else None

    def save_quiz_attempt(self, topic: str, difficulty: str, total_questions: int, score: int, details: List[Dict[str, Any]]) -> Dict[str, Any]:
        aid = new_id()
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO quiz_attempts (id, topic, difficulty, total_questions, score, details_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (aid, topic, difficulty, total_questions, score, json.dumps(details), now),
            )
        return {"id": aid, "topic": topic, "difficulty": difficulty, "total_questions": total_questions, "score": score, "created_at": now}

    def list_quiz_attempts(self) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM quiz_attempts ORDER BY created_at DESC LIMIT 25").fetchall()
            return [{**dict(r), "details": json.loads(r["details_json"] or "[]")} for r in rows]

    def save_mock_exam(self, exam: Dict[str, Any]) -> Dict[str, Any]:
        eid = exam.get("id") or new_id()
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO mock_exams (id, title, topic, total_marks, questions_json, status, created_at) VALUES (?, ?, ?, ?, ?, 'generated', ?)",
                (eid, exam["title"], exam["topic"], exam["total_marks"], json.dumps(exam["questions"]), now),
            )
        return {**exam, "id": eid, "status": "generated", "created_at": now}

    def get_mock_exam(self, exam_id: str) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM mock_exams WHERE id = ?", (exam_id,)).fetchone()
            if not row:
                return None
            d = dict(row)
            d["questions"] = json.loads(d.pop("questions_json"))
            d["answers"] = json.loads(d.pop("answers_json") or "{}")
            return d

    def update_mock_exam_submission(self, exam_id: str, answers: Dict[str, Any], obtained_marks: int) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE mock_exams SET answers_json = ?, obtained_marks = ?, status = 'graded' WHERE id = ?",
                (json.dumps(answers), obtained_marks, exam_id),
            )

    def save_evaluation_run(self, strategy: str, dataset_size: int, metrics: Dict[str, Any]) -> Dict[str, Any]:
        rid = new_id()
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO evaluation_runs (id, strategy, dataset_size, metrics_json, created_at) VALUES (?, ?, ?, ?, ?)",
                (rid, strategy, dataset_size, json.dumps(metrics), now),
            )
        return {"id": rid, "strategy": strategy, "dataset_size": dataset_size, "metrics": metrics, "created_at": now}

    def list_evaluation_runs(self) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM evaluation_runs ORDER BY created_at DESC LIMIT 20").fetchall()
            return [{**dict(r), "metrics": json.loads(r["metrics_json"])} for r in rows]
