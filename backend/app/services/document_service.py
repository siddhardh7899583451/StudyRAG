"""Document management service: validation, deduplication, extraction, indexing, re-indexing, deletion."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.core.config import Settings
from app.core.exceptions import DuplicateDocumentError, NotFoundError
from app.core.logging import get_logger
from app.database.db import Database, new_id
from app.ingestion.chunker import build_document_chunks
from app.ingestion.extractors import extract_document
from app.rag.bm25 import BM25Index
from app.rag.embeddings import EmbeddingProvider
from app.rag.vector_store import VectorStore
from app.security.validators import safe_resolve_path, validate_upload

logger = get_logger(__name__)


class DocumentService:
    def __init__(
        self,
        db: Database,
        settings: Settings,
        embedder: EmbeddingProvider,
        vector_store: VectorStore,
        bm25: BM25Index,
    ):
        self.db = db
        self.settings = settings
        self.embedder = embedder
        self.vector_store = vector_store
        self.bm25 = bm25

    def upload_pending(
        self,
        filename: str,
        content: bytes,
        chunk_strategy: str = "recursive",
    ) -> Dict[str, Any]:
        clean_name, ext = validate_upload(
            filename,
            content,
            self.settings.allowed_extensions,
            self.settings.max_upload_size_mb,
        )
        file_hash = hashlib.sha256(content).hexdigest()
        existing = self.db.find_document_by_hash(file_hash)
        if existing:
            raise DuplicateDocumentError(
                f"Duplicate document detected: '{existing['filename']}' already has the same content."
            )

        doc_id = new_id()
        stored_name = f"{doc_id}_{clean_name}"
        dest_path = safe_resolve_path(self.settings.upload_dir, stored_name)
        dest_path.write_bytes(content)
        doc = self.db.create_document(
            doc_id=doc_id,
            filename=clean_name,
            file_ext=ext,
            file_hash=file_hash,
            file_size_bytes=len(content),
            storage_path=str(dest_path),
            metadata={"chunk_strategy": chunk_strategy},
        )
        self.db.log_activity("document_upload", f"Uploaded '{clean_name}'; indexing queued")
        return doc

    def upload_and_process(
        self,
        filename: str,
        content: bytes,
        chunk_strategy: str = "recursive",
    ) -> Dict[str, Any]:
        doc = self.upload_pending(filename, content, chunk_strategy=chunk_strategy)
        processed = self.process_document(doc["id"], chunk_strategy=chunk_strategy)
        return processed

    def process_document(self, doc_id: str, chunk_strategy: str = "recursive") -> Dict[str, Any]:
        doc = self.db.get_document(doc_id)
        if not doc:
            raise NotFoundError(f"Document {doc_id} not found.")

        file_path = Path(doc["storage_path"])
        try:
            self.db.update_document_status(doc_id, status="processing", extraction_status="extracting")
            extraction = extract_document(file_path, doc["file_ext"])
            if not extraction.pages:
                raise ValueError("No readable text could be extracted from the document.")

            self.db.update_document_status(
                doc_id,
                extraction_status="completed",
                indexing_status="indexing",
                page_count=extraction.page_count,
            )

            embed_fn = self.embedder.embed if chunk_strategy == "semantic" else None
            chunks = build_document_chunks(
                document_id=doc_id,
                filename=doc["filename"],
                pages=extraction.pages,
                chunk_size=self.settings.chunk_size,
                chunk_overlap=self.settings.chunk_overlap,
                parent_chunk_size=self.settings.parent_chunk_size,
                child_chunk_size=self.settings.child_chunk_size,
                strategy=chunk_strategy,
                embed_fn=embed_fn,
            )

            for ch in chunks:
                ch["metadata"]["document_id"] = doc_id

            self.db.save_chunks(doc_id, chunks)
            self.vector_store.delete_document(doc_id)
            self.bm25.delete_document(doc_id)

            texts = [c["content"] for c in chunks]
            embeddings = self.embedder.embed(texts)
            self.vector_store.add_chunks(
                ids=[c["id"] for c in chunks],
                texts=texts,
                embeddings=embeddings,
                metadatas=[c["metadata"] for c in chunks],
            )
            self.bm25.add_chunks(chunks)

            self.db.update_document_status(
                doc_id,
                status="indexed",
                indexing_status="completed",
                chunk_count=len(chunks),
                error_message="",
                metadata={
                    **doc.get("metadata", {}),
                    "extractor": extraction.extractor_used,
                    "chunk_strategy": chunk_strategy,
                },
            )
        except Exception as exc:
            logger.error(f"Failed processing document {doc_id}: {exc}")
            self.db.update_document_status(
                doc_id,
                status="error",
                extraction_status="failed",
                indexing_status="failed",
                error_message=str(exc),
            )
        return self.db.get_document(doc_id)  # type: ignore[return-value]

    def reindex_document(self, doc_id: str, chunk_strategy: str = "recursive") -> Dict[str, Any]:
        doc = self.process_document(doc_id, chunk_strategy=chunk_strategy)
        self.db.log_activity("document_reindex", f"Re-indexed '{doc['filename']}' ({chunk_strategy})")
        return doc

    def delete_document(self, doc_id: str) -> bool:
        doc = self.db.get_document(doc_id)
        if not doc:
            raise NotFoundError(f"Document {doc_id} not found.")
        self.vector_store.delete_document(doc_id)
        self.bm25.delete_document(doc_id)
        storage_path = Path(doc["storage_path"])
        if storage_path.exists():
            storage_path.unlink()
        deleted = self.db.delete_document(doc_id)
        if deleted:
            self.db.log_activity("document_delete", f"Deleted '{doc['filename']}' and cleaned up vectors")
        return deleted

    def list_documents(self) -> List[Dict[str, Any]]:
        return self.db.list_documents()

    def get_document(self, doc_id: str) -> Dict[str, Any]:
        doc = self.db.get_document(doc_id)
        if not doc:
            raise NotFoundError(f"Document {doc_id} not found.")
        return doc
