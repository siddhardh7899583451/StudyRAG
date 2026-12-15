"""FastAPI REST API routes for StudyRAG."""
from __future__ import annotations

import csv
import io
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response

from app.api.container import AppContainer
from app.core.config import BASE_DIR
from app.core.exceptions import StudyRAGError, to_http_exception
from app.rag.llm import LLMBusyError
from app.schemas.api_schemas import (
    AskRequest,
    CompareRequest,
    ConversationCreateRequest,
    ConversationDocsRequest,
    EvaluationRunRequest,
    ExplainRequest,
    FlashcardGenerateRequest,
    FlashcardReviewRequest,
    MockExamCreateRequest,
    MockExamSubmitRequest,
    QuizGenerateRequest,
    QuizSubmitRequest,
    SearchRequest,
    SettingsUpdateRequest,
)


def build_router(container: AppContainer) -> APIRouter:
    router = APIRouter()

    async def _run_inference(operation: Callable[[], Any]) -> Any:
        try:
            return await container.llm.run_serialized(operation)
        except LLMBusyError as exc:
            raise HTTPException(
                status_code=429,
                detail=str(exc),
                headers={"Retry-After": "5"},
            ) from exc

    def _csv_response(rows: List[Dict[str, Any]], columns: List[str], filename: str) -> Response:
        output = io.StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            safe_row = {}
            for key, value in row.items():
                text = str(value) if value is not None else ""
                safe_row[key] = f"'{text}" if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text
            writer.writerow(safe_row)
        return Response(
            content="\ufeff" + output.getvalue(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    def _rate_check(request: Request) -> None:
        client = request.client.host if request.client else "local"
        container.rate_limiter.check(client)

    @router.get("/health")
    def health() -> Dict[str, Any]:
        lm_studio = container.llm.check_health()
        return {
            "status": "ok",
            "app": container.settings.app_name,
            "embedding_backend": container.embedder.backend,
            "vector_backend": container.vector_store.backend_name,
            "indexed_vectors": container.vector_store.count(),
            "lm_studio": lm_studio,
        }

    @router.get("/api/llm/models")
    def list_llm_models() -> Dict[str, Any]:
        return container.llm.check_health()

    @router.get("/api/dashboard")
    def dashboard() -> Dict[str, Any]:
        docs = container.documents.list_documents()
        indexed_docs = [d for d in docs if d["status"] == "indexed"]
        quiz_stats = container.db.get_quiz_stats()
        flashcard_stats = container.db.flashcard_stats()
        return {
            "total_documents": len(docs),
            "indexed_documents": len(indexed_docs),
            "total_questions_asked": container.db.count_user_questions(),
            "total_chunks": sum(d.get("chunk_count", 0) for d in indexed_docs),
            "quiz_average_percent": quiz_stats["average_percent"],
            "quiz_attempts_count": quiz_stats["attempts"],
            "flashcards_total": flashcard_stats["total"],
            "flashcards_mastered": flashcard_stats["mastered"],
            "flashcards_due": flashcard_stats["due"],
            "recent_activity": container.db.get_recent_activity(10),
            "materials": [
                {"id": d["id"], "filename": d["filename"], "status": d["status"], "page_count": d["page_count"], "chunk_count": d["chunk_count"]}
                for d in docs[:8]
            ],
        }

    # --- Documents ---
    @router.get("/api/documents")
    def list_documents() -> List[Dict[str, Any]]:
        return container.documents.list_documents()

    @router.post("/api/documents/upload")
    async def upload_documents(
        request: Request,
        background_tasks: BackgroundTasks,
        files: List[UploadFile] = File(...),
        chunk_strategy: str = Form("recursive"),
    ) -> Dict[str, Any]:
        _rate_check(request)
        uploaded, errors = [], []
        for f in files:
            try:
                content = await f.read()
                doc = container.documents.upload_pending(
                    f.filename or "untitled.txt",
                    content,
                    chunk_strategy=chunk_strategy,
                )
                uploaded.append(doc)
                background_tasks.add_task(container.documents.process_document, doc["id"], chunk_strategy)
            except StudyRAGError as exc:
                errors.append({"filename": f.filename, "error": exc.message})
        return {"uploaded": uploaded, "errors": errors}

    @router.post("/api/documents/load-samples")
    def load_sample_documents(background_tasks: BackgroundTasks) -> Dict[str, Any]:
        samples_dir = BASE_DIR / "data" / "samples"
        loaded, skipped = [], []
        for path in sorted(samples_dir.glob("*.txt")):
            try:
                doc = container.documents.upload_pending(path.name, path.read_bytes(), chunk_strategy="recursive")
                loaded.append(doc)
                background_tasks.add_task(container.documents.process_document, doc["id"], "recursive")
            except StudyRAGError as exc:
                skipped.append({"filename": path.name, "reason": exc.message})
        return {"loaded": loaded, "skipped": skipped}

    @router.post("/api/documents/{doc_id}/reindex")
    def reindex_document(
        doc_id: str,
        background_tasks: BackgroundTasks,
        chunk_strategy: str = "recursive",
    ) -> Dict[str, Any]:
        try:
            doc = container.documents.get_document(doc_id)
            container.db.update_document_status(doc_id, status="processing", indexing_status="queued", error_message="")
            background_tasks.add_task(container.documents.process_document, doc_id, chunk_strategy)
            return container.documents.get_document(doc_id) or doc
        except StudyRAGError as exc:
            raise to_http_exception(exc)

    @router.delete("/api/documents/{doc_id}")
    def delete_document(doc_id: str) -> Dict[str, Any]:
        try:
            deleted = container.documents.delete_document(doc_id)
            return {"deleted": deleted, "document_id": doc_id}
        except StudyRAGError as exc:
            raise to_http_exception(exc)

    @router.get("/api/documents/{doc_id}/summarize")
    def summarize_document(doc_id: str) -> Dict[str, Any]:
        try:
            return container.learning.summarize_document(doc_id)
        except StudyRAGError as exc:
            raise to_http_exception(exc)

    @router.get("/api/documents/{doc_id}/summary/export")
    def export_document_summary(doc_id: str) -> Response:
        try:
            summary = container.learning.summarize_document(doc_id)
        except StudyRAGError as exc:
            raise to_http_exception(exc)
        points = "\n".join(
            f"- {point['point']} *(Source: {point['citation']})*"
            for point in summary["summary_points"]
        ) or "- No extractable key points were found."
        content = (
            f"# {summary['filename']}\n\n"
            f"- Pages: {summary['page_count']}\n"
            f"- Key topics: {', '.join(summary['key_topics']) or 'None detected'}\n\n"
            f"## Evidence-backed key points\n\n{points}\n"
        )
        return Response(
            content=content,
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="studyrag-{doc_id}-summary.md"'},
        )

    # --- RAG QA & Semantic Search ---
    @router.post("/api/rag/ask")
    async def ask_question(request: Request, body: AskRequest) -> Dict[str, Any]:
        _rate_check(request)
        try:
            history = []
            doc_ids = body.doc_ids
            conv_id = body.conversation_id
            if conv_id:
                conv = container.conversations.get(conv_id)
                history = container.conversations.get_controlled_history(conv_id)
                if doc_ids is None and conv.get("selected_doc_ids"):
                    doc_ids = conv["selected_doc_ids"]

            result = await _run_inference(
                lambda: container.rag.answer(
                    body.query,
                    strategy=body.strategy,
                    top_k=body.top_k if body.top_k is not None else container.settings.retrieval_top_k,
                    doc_ids=doc_ids,
                    history=history,
                    difficulty_level=body.difficulty_level,
                )
            )

            if conv_id:
                container.conversations.add_exchange(
                    conv_id,
                    body.query,
                    result["answer"],
                    result["citations"],
                    mode=result["mode"],
                )
            container.db.log_activity("rag_question", f"Answered question ({result['mode']}): {body.query[:60]}")
            return result
        except StudyRAGError as exc:
            raise to_http_exception(exc)

    @router.post("/api/rag/search")
    def semantic_search(request: Request, body: SearchRequest) -> Dict[str, Any]:
        _rate_check(request)
        try:
            return container.rag.retrieve(
                body.query,
                strategy=body.strategy,
                top_k=body.top_k if body.top_k is not None else container.settings.retrieval_top_k,
                doc_ids=body.doc_ids,
                use_compression=False,
            )
        except StudyRAGError as exc:
            raise to_http_exception(exc)

    # --- Learning, Topics, Quiz, Mock Exam, Flashcards, Comparison ---
    @router.post("/api/learning/explain")
    async def explain(body: ExplainRequest) -> Dict[str, Any]:
        try:
            return await _run_inference(
                lambda: container.learning.explain_concept(body.topic, level=body.level, doc_ids=body.doc_ids)
            )
        except StudyRAGError as exc:
            raise to_http_exception(exc)

    @router.get("/api/learning/topics")
    def topics(doc_id: Optional[str] = None) -> List[Dict[str, Any]]:
        doc_ids = [doc_id] if doc_id else None
        return container.learning.extract_topics(doc_ids=doc_ids)

    @router.post("/api/learning/quiz/generate")
    def generate_quiz(body: QuizGenerateRequest) -> Dict[str, Any]:
        return container.learning.generate_quiz(
            body.topic, difficulty=body.difficulty, num_questions=body.num_questions, doc_ids=body.doc_ids
        )

    @router.post("/api/learning/quiz/submit")
    def submit_quiz(body: QuizSubmitRequest) -> Dict[str, Any]:
        return container.learning.submit_quiz(body.topic, body.difficulty, body.answers)

    @router.get("/api/learning/quiz/history")
    def quiz_history() -> List[Dict[str, Any]]:
        return container.db.list_quiz_attempts()

    @router.get("/api/learning/quiz/history/export")
    def export_quiz_history() -> Response:
        attempts = container.db.list_quiz_attempts()
        rows = [
            {
                **attempt,
                "percentage": round(100 * attempt["score"] / max(1, attempt["total_questions"]), 1),
                "details": attempt["details"],
            }
            for attempt in attempts
        ]
        return _csv_response(
            rows,
            ["id", "topic", "difficulty", "score", "total_questions", "percentage", "created_at", "details"],
            "studyrag-quiz-results.csv",
        )

    @router.post("/api/learning/exam/generate")
    def generate_exam(body: MockExamCreateRequest) -> Dict[str, Any]:
        try:
            return container.learning.generate_mock_exam(
                body.title,
                body.topic,
                doc_ids=body.doc_ids,
                mcq_count=body.mcq_count,
                short_count=body.short_count,
                long_count=body.long_count,
            )
        except StudyRAGError as exc:
            raise to_http_exception(exc)

    @router.post("/api/learning/exam/{exam_id}/submit")
    def submit_exam(exam_id: str, body: MockExamSubmitRequest) -> Dict[str, Any]:
        try:
            return container.learning.grade_mock_exam(exam_id, body.answers)
        except StudyRAGError as exc:
            raise to_http_exception(exc)

    @router.get("/api/learning/exam/{exam_id}/export")
    def export_exam_results(exam_id: str) -> Response:
        exam = container.db.get_mock_exam(exam_id)
        if not exam:
            raise to_http_exception(StudyRAGError(f"Mock exam {exam_id} not found.", 404))
        if exam["status"] != "graded":
            raise HTTPException(status_code=409, detail="Submit the mock exam before exporting its results.")
        rows = [
            {
                "question": question["question"],
                "marks": question["marks"],
                "your_answer": exam["answers"].get(question["id"], ""),
                "reference_answer": question.get("correct_answer") or question.get("model_answer", ""),
                "source_citation": question.get("source_citation", ""),
                "obtained_marks": exam["obtained_marks"],
                "total_marks": exam["total_marks"],
                "percentage": round(100 * exam["obtained_marks"] / max(1, exam["total_marks"]), 1),
            }
            for question in exam["questions"]
        ]
        return _csv_response(
            rows,
            [
                "question", "marks", "your_answer", "reference_answer", "source_citation",
                "obtained_marks", "total_marks", "percentage",
            ],
            f"studyrag-exam-{exam_id}.csv",
        )

    @router.post("/api/learning/flashcards/generate")
    def generate_flashcards(body: FlashcardGenerateRequest) -> List[Dict[str, Any]]:
        return container.learning.generate_flashcards(
            body.topic, difficulty=body.difficulty, count=body.count, doc_ids=body.doc_ids
        )

    @router.get("/api/learning/flashcards")
    def list_flashcards(
        topic: Optional[str] = None,
        difficulty: Optional[str] = None,
        due_only: bool = False,
    ) -> List[Dict[str, Any]]:
        return container.db.list_flashcards(topic=topic, difficulty=difficulty, due_only=due_only)

    @router.get("/api/learning/flashcards/export")
    def export_flashcards() -> Response:
        cards = container.db.list_flashcards()
        return _csv_response(
            cards,
            [
                "front", "back", "topic", "difficulty", "source_citation", "review_status",
                "correct_count", "incorrect_count", "ease_factor", "interval_days",
                "next_review_at", "repetitions",
            ],
            "studyrag-flashcards.csv",
        )

    @router.get("/api/learning/flashcards/export/anki")
    def export_flashcards_anki() -> Response:
        cards = container.db.list_flashcards()
        output = io.StringIO(newline="")
        writer = csv.writer(output, delimiter="\t", lineterminator="\n")
        for card in cards:
            back = card["back"]
            citation = card.get("source_citation", "")
            if citation and citation.casefold() not in back.casefold():
                back = f"{back}\n\nSource: {citation}"
            topic_tag = re.sub(r"[^A-Za-z0-9_-]+", "_", card.get("topic", "").strip()).strip("_") or "general"
            difficulty_tag = re.sub(r"[^A-Za-z0-9_-]+", "_", card.get("difficulty", "").strip()).strip("_") or "beginner"
            writer.writerow([card["front"], back, f"studyrag topic_{topic_tag} difficulty_{difficulty_tag}"])
        return Response(
            content=output.getvalue(),
            media_type="text/plain; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="studyrag-flashcards-anki.txt"'},
        )

    @router.get("/api/learning/flashcards/stats")
    def flashcard_stats() -> Dict[str, int]:
        return container.db.flashcard_stats()

    @router.post("/api/learning/flashcards/{card_id}/review")
    def review_flashcard(card_id: str, body: FlashcardReviewRequest) -> Dict[str, Any]:
        updated = container.db.review_flashcard(card_id, body.correct)
        if not updated:
            raise to_http_exception(StudyRAGError("Flashcard not found.", 404))
        return updated

    @router.post("/api/learning/compare")
    def compare_documents(body: CompareRequest) -> Dict[str, Any]:
        try:
            return container.learning.compare_documents(body.doc_ids)
        except StudyRAGError as exc:
            raise to_http_exception(exc)

    # --- Conversations ---
    @router.get("/api/conversations")
    def list_conversations() -> List[Dict[str, Any]]:
        return container.conversations.list_all()

    @router.post("/api/conversations")
    def create_conversation(body: ConversationCreateRequest) -> Dict[str, Any]:
        return container.conversations.create(title=body.title, selected_doc_ids=body.selected_doc_ids)

    @router.get("/api/conversations/{conversation_id}")
    def get_conversation(conversation_id: str) -> Dict[str, Any]:
        try:
            return container.conversations.get(conversation_id)
        except StudyRAGError as exc:
            raise to_http_exception(exc)

    @router.put("/api/conversations/{conversation_id}/documents")
    def update_conversation_docs(conversation_id: str, body: ConversationDocsRequest) -> Dict[str, Any]:
        try:
            return container.conversations.update_docs(conversation_id, body.doc_ids)
        except StudyRAGError as exc:
            raise to_http_exception(exc)

    @router.post("/api/conversations/{conversation_id}/clear")
    def clear_conversation(conversation_id: str) -> Dict[str, Any]:
        try:
            return container.conversations.clear(conversation_id)
        except StudyRAGError as exc:
            raise to_http_exception(exc)

    @router.delete("/api/conversations/{conversation_id}")
    def delete_conversation(conversation_id: str) -> Dict[str, Any]:
        try:
            return {"deleted": container.conversations.delete(conversation_id)}
        except StudyRAGError as exc:
            raise to_http_exception(exc)

    # --- Evaluation & Settings ---
    @router.post("/api/evaluation/run")
    def run_evaluation(body: EvaluationRunRequest) -> Dict[str, Any]:
        try:
            return container.evaluator.run_comparison(top_k=body.top_k, max_items=body.max_items)
        except Exception as exc:
            raise to_http_exception(StudyRAGError(str(exc), 400))

    @router.get("/api/evaluation/runs")
    def list_evaluation_runs() -> List[Dict[str, Any]]:
        return container.db.list_evaluation_runs()

    @router.get("/api/settings")
    def get_settings() -> Dict[str, Any]:
        return {
            "lm_studio_base_url": container.llm.base_url,
            "lm_studio_model": container.llm.model,
            "enable_reranker": container.reranker.enabled,
            "enable_context_compression": container.rag.enable_compression,
            "retrieval_top_k": container.settings.retrieval_top_k,
            "embedding_model": container.settings.embedding_model,
            "vector_backend": container.vector_store.backend_name,
        }

    @router.put("/api/settings")
    def update_settings(body: SettingsUpdateRequest) -> Dict[str, Any]:
        if body.lm_studio_model is not None:
            container.llm.model = body.lm_studio_model
        if body.lm_studio_base_url is not None:
            container.llm.base_url = body.lm_studio_base_url.rstrip("/")
        if body.enable_reranker is not None:
            container.reranker.enabled = body.enable_reranker
        if body.enable_context_compression is not None:
            container.rag.enable_compression = body.enable_context_compression
        if body.retrieval_top_k is not None:
            container.settings.retrieval_top_k = body.retrieval_top_k
        return get_settings()

    return router
