"""API endpoint, learning modules, quiz, mock exam, flashcards, and conversation history tests."""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings
from app.main import create_app
from app.rag.llm import LLMBusyError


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
            lm_studio_base_url="http://127.0.0.1:19999/v1",
        )
        self.app = create_app(self.cfg)
        self.client = TestClient(self.app)

    def test_backend_root_redirects_to_frontend(self) -> None:
        response = self.client.get("/", follow_redirects=False)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["location"], "http://127.0.0.1:5173")

    def test_health_reports_online_loaded_empty_and_offline_states(self) -> None:
        states = [
            {
                "available": True,
                "reachable": True,
                "model_loaded": True,
                "models": ["model-a"],
                "active_model_id": "model-a",
                "configured_model": "model-a",
                "error": None,
            },
            {
                "available": False,
                "reachable": True,
                "model_loaded": False,
                "models": [],
                "active_model_id": None,
                "configured_model": "model-a",
                "error": "LM Studio is running, but no model is loaded.",
            },
            {
                "available": False,
                "reachable": False,
                "model_loaded": False,
                "models": [],
                "active_model_id": None,
                "configured_model": "model-a",
                "error": "LM Studio server is unreachable at configured base URL.",
            },
        ]

        for state in states:
            with self.subTest(state=state):
                with patch.object(self.app.state.container.llm, "check_health", return_value=state):
                    response = self.client.get("/health")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["lm_studio"], state)

    def test_busy_inference_returns_http_429(self) -> None:
        with patch.object(
            self.app.state.container.llm,
            "run_serialized",
            new_callable=AsyncMock,
            side_effect=LLMBusyError(),
        ):
            response = self.client.post("/api/rag/ask", json={"query": "Explain the topic."})

        self.assertEqual(response.status_code, 429)
        self.assertEqual(
            response.json()["detail"],
            "Local model is currently generating another response. Please wait.",
        )

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_end_to_end_learning_workflow(self) -> None:
        # 1. Health & Dashboard
        h = self.client.get("/health")
        self.assertEqual(h.status_code, 200)
        self.assertEqual(h.json()["status"], "ok")
        self.assertIn("lm_studio", h.json())

        with patch.object(
            self.app.state.container.llm,
            "check_health",
            return_value={
                "available": True,
                "models": ["qwen-local"],
                "configured_model": "qwen-local",
                "error": None,
            },
        ):
            model_status = self.client.get("/api/llm/models")
        self.assertEqual(model_status.status_code, 200)
        self.assertEqual(model_status.json()["models"], ["qwen-local"])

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
        self.assertEqual(ask1.json()["retrieval_strategy"], "hybrid_rerank")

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
        self.assertIn("Page", exp.json()["summary_text"])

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
        self.assertTrue(all(len(q["choices"]) >= 3 for q in quiz["questions"]))
        self.assertTrue(all(not any(choice.startswith("Option ") for choice in q["choices"]) for q in quiz["questions"]))
        self.assertTrue(all(q["source_citation"] in q["explanation"] for q in quiz["questions"]))
        answers = [{"selected": q["correct_answer"], "correct_answer": q["correct_answer"]} for q in quiz["questions"]]
        sub = self.client.post(
            "/api/learning/quiz/submit",
            json={"topic": "Virtual Memory", "difficulty": "beginner", "answers": answers},
        )
        self.assertEqual(sub.status_code, 200)
        self.assertEqual(sub.json()["score"], len(quiz["questions"]))
        quiz_export = self.client.get("/api/learning/quiz/history/export")
        self.assertEqual(quiz_export.status_code, 200)
        self.assertIn("text/csv", quiz_export.headers["content-type"])
        self.assertIn("percentage", quiz_export.text)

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
        exam_export = self.client.get(f"/api/learning/exam/{exam['id']}/export")
        self.assertEqual(exam_export.status_code, 200)
        self.assertIn("source_citation", exam_export.text)

        # 8. Flashcards
        cards = self.client.post(
            "/api/learning/flashcards/generate",
            json={"topic": "ACID Transactions", "difficulty": "intermediate", "count": 3},
        ).json()
        self.assertGreater(len(cards), 0)
        self.assertTrue(all("what does" in card["front"].lower() for card in cards))
        self.assertTrue(all(card["source_citation"] in card["back"] for card in cards))
        flashcard_export = self.client.get("/api/learning/flashcards/export")
        self.assertEqual(flashcard_export.status_code, 200)
        self.assertIn("ease_factor", flashcard_export.text)
        anki_export = self.client.get("/api/learning/flashcards/export/anki")
        self.assertEqual(anki_export.status_code, 200)
        self.assertIn("text/plain", anki_export.headers["content-type"])
        anki_fields = anki_export.text.splitlines()[0].split("\t")
        self.assertEqual(len(anki_fields), 3)
        self.assertTrue(any(card["source_citation"] in anki_export.text for card in cards))
        self.assertIn("studyrag", anki_fields[2])
        rev = self.client.post(f"/api/learning/flashcards/{cards[0]['id']}/review", json={"correct": True})
        self.assertEqual(rev.status_code, 200)
        self.assertEqual(rev.json()["review_status"], "learning")
        self.assertEqual(rev.json()["interval_days"], 1)
        stats = self.client.get("/api/learning/flashcards/stats").json()
        self.assertEqual(stats["total"], len(cards))
        self.assertGreaterEqual(stats["due"], 0)

        # 9. Document Comparison & Summarization
        cmp_res = self.client.post("/api/learning/compare", json={"doc_ids": doc_ids[:2]})
        self.assertEqual(cmp_res.status_code, 200)
        self.assertEqual(len(cmp_res.json()["documents"]), 2)

        summ = self.client.get(f"/api/documents/{doc_ids[0]}/summarize")
        self.assertEqual(summ.status_code, 200)
        self.assertGreater(len(summ.json()["summary_points"]), 0)
        summary_export = self.client.get(f"/api/documents/{doc_ids[0]}/summary/export")
        self.assertEqual(summary_export.status_code, 200)
        self.assertIn("Evidence-backed key points", summary_export.text)

        # 10. Dashboard reflects activity
        dash = self.client.get("/api/dashboard").json()
        self.assertEqual(dash["total_documents"], 3)
        self.assertEqual(dash["indexed_documents"], 3)
        self.assertGreaterEqual(dash["total_questions_asked"], 2)
        self.assertEqual(dash["quiz_attempts_count"], 1)
        self.assertEqual(dash["quiz_average_percent"], 100.0)
        self.assertEqual(dash["flashcards_total"], 3)
        self.assertGreaterEqual(dash["flashcards_due"], 0)

    def test_document_search_settings_conversation_and_evaluation_routes(self) -> None:
        samples = self.client.post("/api/documents/load-samples")
        self.assertEqual(samples.status_code, 200)
        doc_ids = [doc["id"] for doc in samples.json()["loaded"]]
        self.assertGreaterEqual(len(doc_ids), 2)

        search = self.client.post(
            "/api/rag/search",
            json={"query": "What is virtual memory?", "strategy": "hybrid", "top_k": 3},
        )
        self.assertEqual(search.status_code, 200)
        self.assertGreater(len(search.json()["results"]), 0)
        self.assertEqual(search.json()["strategy"], "hybrid")

        upload = self.client.post(
            "/api/documents/upload",
            files=[("files", ("api_upload.txt", b"API uploads index this local study material.", "text/plain"))],
            data={"chunk_strategy": "recursive"},
        )
        self.assertEqual(upload.status_code, 200)
        uploaded = upload.json()["uploaded"]
        self.assertEqual(len(uploaded), 1)
        uploaded_id = uploaded[0]["id"]
        self.assertEqual(uploaded[0]["status"], "pending")
        uploaded_after_background = next(
            document for document in self.client.get("/api/documents").json() if document["id"] == uploaded_id
        )
        self.assertEqual(uploaded_after_background["status"], "indexed")

        reindexed = self.client.post(f"/api/documents/{uploaded_id}/reindex")
        self.assertEqual(reindexed.status_code, 200)
        self.assertEqual(reindexed.json()["status"], "processing")
        reindexed_after_background = next(
            document for document in self.client.get("/api/documents").json() if document["id"] == uploaded_id
        )
        self.assertEqual(reindexed_after_background["status"], "indexed")
        deleted = self.client.delete(f"/api/documents/{uploaded_id}")
        self.assertEqual(deleted.status_code, 200)
        self.assertTrue(deleted.json()["deleted"])

        conversation = self.client.post(
            "/api/conversations",
            json={"title": "Route coverage", "selected_doc_ids": doc_ids[:1]},
        )
        self.assertEqual(conversation.status_code, 200)
        conversation_id = conversation.json()["id"]
        updated = self.client.put(
            f"/api/conversations/{conversation_id}/documents",
            json={"doc_ids": doc_ids[:2]},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(len(updated.json()["selected_doc_ids"]), 2)
        self.assertEqual(self.client.get("/api/conversations").status_code, 200)
        self.assertEqual(self.client.get(f"/api/conversations/{conversation_id}").status_code, 200)
        self.assertTrue(self.client.delete(f"/api/conversations/{conversation_id}").json()["deleted"])

        settings = self.client.get("/api/settings")
        self.assertEqual(settings.status_code, 200)
        updated_settings = self.client.put(
            "/api/settings",
            json={
                "lm_studio_model": "test-model",
                "lm_studio_base_url": "http://127.0.0.1:19999/v1/",
                "enable_context_compression": False,
                "retrieval_top_k": 7,
            },
        )
        self.assertEqual(updated_settings.status_code, 200)
        self.assertEqual(updated_settings.json()["lm_studio_model"], "test-model")
        self.assertEqual(updated_settings.json()["lm_studio_base_url"], "http://127.0.0.1:19999/v1")
        self.assertEqual(updated_settings.json()["retrieval_top_k"], 7)
        self.assertFalse(updated_settings.json()["enable_context_compression"])

        rag = self.app.state.container.rag
        with patch.object(rag, "retrieve", wraps=rag.retrieve) as retrieve:
            search_default = self.client.post(
                "/api/rag/search",
                json={"query": "What is virtual memory?", "strategy": "hybrid"},
            )
        self.assertEqual(search_default.status_code, 200)
        self.assertEqual(retrieve.call_args.kwargs["top_k"], 7)

        with patch.object(rag, "answer", return_value={"answer": "ok", "citations": [], "mode": "test"}) as answer:
            ask_default = self.client.post("/api/rag/ask", json={"query": "What is virtual memory?"})
        self.assertEqual(ask_default.status_code, 200)
        self.assertEqual(answer.call_args.kwargs["top_k"], 7)

        evaluation = self.client.post(
            "/api/evaluation/run",
            json={"top_k": 3, "max_items": 5},
        )
        self.assertEqual(evaluation.status_code, 200)
        self.assertEqual(len(evaluation.json()["strategies"]), 4)
        self.assertEqual(self.client.get("/api/evaluation/runs").status_code, 200)


if __name__ == "__main__":
    unittest.main()
