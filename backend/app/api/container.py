"""Application service container wiring DB, RAG, Learning, Conversation, and Evaluation."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from app.core.config import BASE_DIR, Settings, settings
from app.database.db import Database
from app.evaluation.runner import EvaluationRunner
from app.rag.bm25 import BM25Index
from app.rag.embeddings import EmbeddingProvider
from app.rag.llm import LocalLLMClient
from app.rag.pipeline import RAGPipeline
from app.rag.reranker import Reranker
from app.rag.vector_store import VectorStore
from app.security.validators import SlidingWindowRateLimiter
from app.services.conversation_service import ConversationService
from app.services.document_service import DocumentService
from app.services.learning_service import LearningService


class AppContainer:
    def __init__(self, cfg: Optional[Settings] = None):
        self.settings = cfg or settings
        self.settings.ensure_directories()

        self.db = Database(self.settings.db_path)
        self.embedder = EmbeddingProvider(
            model_name=self.settings.embedding_model,
            device=self.settings.embedding_device,
        )
        self.vector_store = VectorStore(
            persist_dir=self.settings.vector_dir,
            backend=self.settings.vector_backend,
        )
        self.bm25 = BM25Index(persist_dir=self.settings.bm25_dir)
        self.reranker = Reranker(
            model_name=self.settings.reranker_model,
            enabled=self.settings.enable_reranker,
        )
        self.llm = LocalLLMClient(
            base_url=self.settings.lm_studio_base_url,
            model=self.settings.lm_studio_model,
            timeout=self.settings.lm_studio_read_timeout_seconds,
            connect_timeout=self.settings.lm_studio_connect_timeout_seconds,
            stream_read_timeout=self.settings.lm_studio_stream_read_timeout_seconds,
            write_timeout=self.settings.lm_studio_write_timeout_seconds,
            pool_timeout=self.settings.lm_studio_pool_timeout_seconds,
            acquire_timeout=self.settings.lm_studio_acquire_timeout_seconds,
            max_tokens=self.settings.lm_studio_max_tokens,
            temperature=self.settings.lm_studio_temperature,
            seed=self.settings.lm_studio_seed,
            max_prompt_tokens=self.settings.lm_studio_max_prompt_tokens,
        )
        self.rag = RAGPipeline(
            embedder=self.embedder,
            vector_store=self.vector_store,
            bm25=self.bm25,
            reranker=self.reranker,
            llm=self.llm,
            rrf_k=self.settings.rrf_k,
            enable_compression=self.settings.enable_context_compression,
        )
        self.documents = DocumentService(
            db=self.db,
            settings=self.settings,
            embedder=self.embedder,
            vector_store=self.vector_store,
            bm25=self.bm25,
        )
        self.learning = LearningService(db=self.db, rag=self.rag)
        self.conversations = ConversationService(
            db=self.db,
            max_turns=self.settings.max_conversation_turns,
            max_context_chars=self.settings.max_context_chars,
        )
        self.evaluator = EvaluationRunner(
            db=self.db,
            rag=self.rag,
            dataset_path=BASE_DIR / "evaluation" / "dataset.json",
            reports_dir=BASE_DIR / "evaluation" / "reports",
        )
        self.rate_limiter = SlidingWindowRateLimiter(
            max_requests=self.settings.rate_limit_requests,
            window_seconds=self.settings.rate_limit_window_seconds,
        )


def create_container(cfg: Optional[Settings] = None) -> AppContainer:
    return AppContainer(cfg)
