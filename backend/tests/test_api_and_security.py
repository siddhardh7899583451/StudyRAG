"""API endpoint, learning modules, quiz, mock exam, flashcards, and conversation history tests."""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings
from app.main import create_app


class TestStudyRAGAPI(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="studyrag_api_"))
        self.cfg = Settings(
            storage_dir=self.tmp / "storage",
            upload_dir=self.tmp / "storage" / "uploads",
            vector_dir=self.tmp / "storage" / "vectors",
            bm25_dir=self.tmp / "storage" / "bm25",
            db_path=self.tmp / "storage" / "db" / "api_test.db",
            vector_backend="numpy",
            ollama_base_url="http://127.0.0.1:19999",
        )
        self.app = create_app(self.cfg)
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_end_to_end_learning_workflow(self) -> None:
        # 1. Health & Dashboard
        h = self.client.get("/health")
        self.assertEqual(h.status_code, 200)
        self.assertEqual(h.json()["status"], "ok")

        # 2. Load sample documents
        res = self.client.post("/api/documents/load-samples")
        self.assertEqual(res.status_code, 200)
        loaded = res.json()["loaded"]
        self.assertEqual(len(loaded), 3)
        doc_ids = [d["id"] for d in loaded]

        # 3. Conversation + Context-Aware RAG QA
        conv = self.client.post("/api/conversations", json={"title": "ML Study", "selected_doc_ids": doc_ids}).json()
        cid = conv["id"]

        ask1 = self.client.post(
            "/api/rag/ask",
            json={"query": "What is the bias-variance tradeoff?", "conversation_id": cid},
        )
        self.assertEqual(ask1.status_code, 200)
        self.assertFalse(ask1.json()["insufficient_evidence"])
        self.assertGreater(len(ask1.json()["citations"]), 0)

        # Follow-up with pronoun
        ask2 = self.client.post(
            "/api/rag/ask",
            json={"query": "How does regularization reduce it?", "conversation_id": cid},
        )
        self.assertEqual(ask2.status_code, 200)
        self.assertIn("bias", ask2.json()["rewritten_query"].lower())

        # Clear conversation
        clr = self.client.post(f"/api/conversations/{cid}/clear")
        self.assertEqual(clr.status_code, 200)
        self.assertEqual(len(clr.json()["messages"]), 0)

        # 4. Beginner Learning Mode
        exp = self.client.post(
            "/api/learning/explain",
            json={"topic": "Gradient Descent", "level": "absolute_beginner"},
        )
        self.assertEqual(exp.status_code, 200)
        self.assertIn("flowchart", exp.json()["mermaid_diagram"])

        # 5. Topic Intelligence
        topics = self.client.get("/api/learning/topics")
        self.assertEqual(topics.status_code, 200)
        self.assertGreater(len(topics.json()), 0)

        # 6. Quiz Generation & Submission
        quiz = self.client.post(
            "/api/learning/quiz/generate",
            json={"topic": "Virtual Memory", "difficulty": "beginner", "num_questions": 3},
        ).json()
        self.assertGreater(len(quiz["questions"]), 0)
        answers = [{"selected": q["correct_answer"], "correct_answer": q["correct_answer"]} for q in quiz["questions"]]
        sub = self.client.post(
            "/api/learning/quiz/submit",
            json={"topic": "Virtual Memory", "difficulty": "beginner", "answers": answers},
        )
        self.assertEqual(sub.status_code, 200)
        self.assertEqual(sub.json()["score"], len(quiz["questions"]))

        # 7. Mock Examination
        exam = self.client.post(
            "/api/learning/exam/generate",
            json={"title": "OS Midterm", "topic": "Paging and TLB", "mcq_count": 2, "short_count": 1, "long_count": 1},
        ).json()
        self.assertGreater(exam["total_marks"], 0)
        exam_ans = {
            q["id"]: (q.get("correct_answer") or q.get("model_answer") or "")
            for q in exam["questions"]
        }
        graded = self.client.post(f"/api/learning/exam/{exam['id']}/submit", json={"answers": exam_ans})
        self.assertEqual(graded.status_code, 200)
        self.assertGreater(graded.json()["percentage"], 50.0)

        # 8. Flashcards
        cards = self.client.post(
            "/api/learning/flashcards/generate",
            json={"topic": "ACID Transactions", "difficulty": "intermediate", "count": 3},
        ).json()
        self.assertGreater(len(cards), 0)
        rev = self.client.post(f"/api/learning/flashcards/{cards[0]['id']}/review", json={"correct": True})
        self.assertEqual(rev.status_code, 200)
        self.assertEqual(rev.json()["review_status"], "mastered")

        # 9. Document Comparison & Summarization
        cmp_res = self.client.post("/api/learning/compare", json={"doc_ids": doc_ids[:2]})
        self.assertEqual(cmp_res.status_code, 200)
        self.assertEqual(len(cmp_res.json()["documents"]), 2)

        summ = self.client.get(f"/api/documents/{doc_ids[0]}/summarize")
        self.assertEqual(summ.status_code, 200)
        self.assertGreater(len(summ.json()["summary_points"]), 0)

        # 10. Dashboard reflects activity
        dash = self.client.get("/api/dashboard").json()
        self.assertEqual(dash["total_documents"], 3)
        self.assertEqual(dash["indexed_documents"], 3)
        self.assertGreaterEqual(dash["total_questions_asked"], 2)


if __name__ == "__main__":
    unittest.main()
