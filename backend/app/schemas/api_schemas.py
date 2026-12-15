"""Pydantic request and response schemas for StudyRAG API."""
from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    conversation_id: Optional[str] = None
    doc_ids: Optional[List[str]] = None
    strategy: str = "hybrid_rerank"
    top_k: Optional[int] = Field(default=None, ge=1, le=20)
    difficulty_level: Optional[str] = None


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000)
    strategy: str = "hybrid_rerank"
    top_k: Optional[int] = Field(default=None, ge=1, le=20)
    doc_ids: Optional[List[str]] = None


class ExplainRequest(BaseModel):
    topic: str = Field(..., min_length=1, max_length=300)
    level: str = "beginner"
    doc_ids: Optional[List[str]] = None


class QuizGenerateRequest(BaseModel):
    topic: str = Field(..., min_length=1, max_length=300)
    difficulty: str = "beginner"
    num_questions: int = Field(default=5, ge=1, le=15)
    doc_ids: Optional[List[str]] = None


class QuizSubmitRequest(BaseModel):
    topic: str
    difficulty: str = "beginner"
    answers: List[Dict[str, str]]


class MockExamCreateRequest(BaseModel):
    title: str = "StudyRAG Mock Exam"
    topic: str = Field(..., min_length=1, max_length=300)
    doc_ids: Optional[List[str]] = None
    mcq_count: int = Field(default=3, ge=1, le=10)
    short_count: int = Field(default=2, ge=0, le=5)
    long_count: int = Field(default=1, ge=0, le=3)


class MockExamSubmitRequest(BaseModel):
    answers: Dict[str, str]


class FlashcardGenerateRequest(BaseModel):
    topic: str = Field(..., min_length=1, max_length=300)
    difficulty: str = "beginner"
    count: int = Field(default=5, ge=1, le=15)
    doc_ids: Optional[List[str]] = None


class FlashcardReviewRequest(BaseModel):
    correct: bool


class CompareRequest(BaseModel):
    doc_ids: List[str] = Field(..., min_length=2)


class ConversationCreateRequest(BaseModel):
    title: str = "New Study Session"
    selected_doc_ids: Optional[List[str]] = None


class ConversationDocsRequest(BaseModel):
    doc_ids: List[str]


class EvaluationRunRequest(BaseModel):
    top_k: int = Field(default=5, ge=1, le=10)
    max_items: int = Field(default=100, ge=5, le=100)


class SettingsUpdateRequest(BaseModel):
    lm_studio_model: Optional[str] = None
    lm_studio_base_url: Optional[str] = None
    enable_reranker: Optional[bool] = None
    enable_context_compression: Optional[bool] = None
    retrieval_top_k: Optional[int] = Field(default=None, ge=1, le=20)
