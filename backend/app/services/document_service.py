"""Document management service: validation, deduplication, extraction, indexing, re-indexing, deletion."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Dict, List

from app.core.config import Settings
from app.core.exceptions import DuplicateDocumentError, NotFoundError, SecurityViolationError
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
        try:
            doc = self.db.create_document(
                doc_id=doc_id,
                filename=clean_name,
                file_ext=ext,
                file_hash=file_hash,
                file_size_bytes=len(content),
                storage_path=str(dest_path),
                metadata={"chunk_strategy": chunk_strategy},
            )
        except Exception:
            try:
                dest_path.unlink()
            except OSError as cleanup_error:
                logger.error(f"Failed to remove unregistered upload {dest_path}: {cleanup_error}")
            raise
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

        previous_chunks = self.db.get_chunks_for_document(doc_id)
        old_chunk_ids = [chunk["id"] for chunk in previous_chunks]
        index_writes_started = False
        attempted_chunk_ids: List[str] = []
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

            if not chunks:
                raise ValueError("No searchable text chunks could be created from the document.")

            texts = [c["content"] for c in chunks]
            attempted_chunk_ids = [c["id"] for c in chunks]
            embeddings = self.embedder.embed(texts)
            index_writes_started = True
            self.vector_store.add_chunks(
                ids=[c["id"] for c in chunks],
                texts=texts,
                embeddings=embeddings,
                metadatas=[c["metadata"] for c in chunks],
            )
            self.bm25.add_chunks(chunks)
            self.db.save_chunks(doc_id, chunks)
            self.vector_store.delete_chunks(old_chunk_ids)
            self.bm25.delete_chunks(old_chunk_ids)

            expected_ids = {chunk["id"] for chunk in chunks}
            if (
                self.vector_store.document_chunk_ids(doc_id) != expected_ids
                or self.bm25.document_chunk_ids(doc_id) != expected_ids
            ):
                raise RuntimeError("Vector and keyword indexes do not match the committed document chunks.")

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
            if previous_chunks:
                try:
                    self.db.save_chunks(doc_id, previous_chunks)
                    if index_writes_started:
                        self._replace_document_indexes(doc_id, previous_chunks)
                    self.db.update_document_status(
                        doc_id,
                        status="indexed",
                        indexing_status="completed",
                        chunk_count=len(previous_chunks),
                        error_message=f"Re-indexing failed; the previous index was restored: {exc}",
                    )
                except Exception as recovery_error:
                    logger.error(f"Failed restoring document {doc_id} after indexing error: {recovery_error}")
                    self.db.update_document_status(
                        doc_id,
                        status="error",
                        extraction_status="failed",
                        indexing_status="failed",
                        error_message=f"{exc}; restoring the previous index also failed: {recovery_error}",
                    )
            else:
                if attempted_chunk_ids:
                    try:
                        self.vector_store.delete_chunks(attempted_chunk_ids)
                        self.bm25.delete_chunks(attempted_chunk_ids)
                    except Exception as cleanup_error:
                        logger.error(
                            f"Failed to clean failed new index for document {doc_id}: {cleanup_error}"
                        )
                self.db.update_document_status(
                    doc_id,
                    status="error",
                    extraction_status="failed",
                    indexing_status="failed",
                    error_message=str(exc),
                )
        return self.db.get_document(doc_id)  # type: ignore[return-value]

    def _replace_document_indexes(self, doc_id: str, chunks: List[Dict[str, Any]]) -> None:
        self.vector_store.delete_document(doc_id)
        self.bm25.delete_document(doc_id)
        if not chunks:
            return

        texts = [chunk["content"] for chunk in chunks]
        self.vector_store.add_chunks(
            ids=[chunk["id"] for chunk in chunks],
            texts=texts,
            embeddings=self.embedder.embed(texts),
            metadatas=[chunk.get("metadata", {}) for chunk in chunks],
        )
        self.bm25.add_chunks(chunks)

    def _document_storage_path(self, doc: Dict[str, Any]) -> Path:
        base_dir = self.settings.upload_dir.resolve()
        stored_path = Path(doc["storage_path"]).resolve()
        try:
            relative_path = stored_path.relative_to(base_dir)
        except ValueError as exc:
            raise SecurityViolationError("Stored document path is outside the configured upload directory.") from exc
        return safe_resolve_path(base_dir, str(relative_path))

    def _complete_document_deletion(self, doc: Dict[str, Any]) -> bool:
        doc_id = str(doc["id"])
        self.vector_store.delete_document(doc_id)
        self.bm25.delete_document(doc_id)
        storage_path = self._document_storage_path(doc)
        if storage_path.exists():
            storage_path.unlink()
        return self.db.delete_document(doc_id)

    def recover_incomplete_operations(self) -> None:
        """Repair interrupted document/index work from the SQLite source of truth."""
        for doc in self.db.list_documents():
            if doc["status"] == "deleting":
                try:
                    self._complete_document_deletion(doc)
                except Exception as exc:
                    logger.error(f"Document deletion recovery failed for {doc['id']}: {exc}")

        documents = self.db.list_documents()
        known_document_ids = {str(doc["id"]) for doc in documents}
        orphaned_ids = (self.vector_store.document_ids() | self.bm25.document_ids()) - known_document_ids
        for doc_id in orphaned_ids:
            try:
                self.vector_store.delete_document(doc_id)
                self.bm25.delete_document(doc_id)
            except Exception as exc:
                logger.error(f"Orphaned index cleanup failed for document {doc_id}: {exc}")

        for doc in documents:
            doc_id = str(doc["id"])
            chunks = self.db.get_chunks_for_document(doc_id)
            expected_ids = {chunk["id"] for chunk in chunks}
            indexes_match = (
                self.vector_store.document_chunk_ids(doc_id) == expected_ids
                and self.bm25.document_chunk_ids(doc_id) == expected_ids
            )
            needs_repair = (
                doc["status"] in {"processing", "error"}
                or not indexes_match
                or (doc["status"] == "indexed" and not chunks)
            )
            if not needs_repair:
                continue

            try:
                self._replace_document_indexes(doc_id, chunks)
                if chunks:
                    error_message = (
                        f"Recovered the last committed index after an interrupted operation. "
                        f"Previous error: {doc['error_message']}"
                        if doc.get("error_message")
                        else "Rebuilt inconsistent indexes from the committed SQLite chunks."
                    )
                    self.db.update_document_status(
                        doc_id,
                        status="indexed",
                        extraction_status="completed",
                        indexing_status="completed",
                        chunk_count=len(chunks),
                        error_message=error_message,
                    )
                elif doc["status"] in {"processing", "error", "indexed"}:
                    self.db.update_document_status(
                        doc_id,
                        status="error",
                        indexing_status="failed",
                        chunk_count=0,
                        error_message="No committed chunks are available to recover this document index.",
                    )
            except Exception as exc:
                logger.error(f"Document index recovery failed for {doc_id}: {exc}")
                self.db.update_document_status(
                    doc_id,
                    status="error",
                    indexing_status="failed",
                    error_message=f"Document index recovery failed: {exc}",
                )

    def reindex_document(self, doc_id: str, chunk_strategy: str = "recursive") -> Dict[str, Any]:
        doc = self.process_document(doc_id, chunk_strategy=chunk_strategy)
        self.db.log_activity("document_reindex", f"Re-indexed '{doc['filename']}' ({chunk_strategy})")
        return doc

    def delete_document(self, doc_id: str) -> bool:
        doc = self.db.get_document(doc_id)
        if not doc:
            raise NotFoundError(f"Document {doc_id} not found.")
        self.db.update_document_status(
            doc_id,
            status="deleting",
            indexing_status="deleting",
            error_message="",
        )
        deleted = self._complete_document_deletion(doc)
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
