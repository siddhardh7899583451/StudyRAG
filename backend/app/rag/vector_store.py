"""Persistent vector store using ChromaDB with a local NumPy + JSON fallback."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from app.core.logging import get_logger

logger = get_logger(__name__)


class VectorStore:
    """Unified vector index supporting metadata filtering and document deletion."""

    def __init__(self, persist_dir: Path, backend: str = "auto"):
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.backend_name = "numpy"
        self._chroma_collection = None

        self._ids: List[str] = []
        self._texts: List[str] = []
        self._metadatas: List[Dict[str, Any]] = []
        self._embeddings: Optional[np.ndarray] = None
        self._numpy_meta_path = self.persist_dir / "vectors_meta.json"
        self._numpy_emb_path = self.persist_dir / "vectors_emb.npy"

        if backend in ("auto", "chromadb"):
            if self._init_chromadb():
                return
        self._load_numpy_store()

    def _init_chromadb(self) -> bool:
        try:
            import chromadb  # type: ignore

            client = chromadb.PersistentClient(path=str(self.persist_dir / "chroma"))
            self._chroma_collection = client.get_or_create_collection(
                name="studyrag_chunks",
                metadata={"hnsw:space": "cosine"},
            )
            self.backend_name = "chromadb"
            logger.info("Initialized ChromaDB persistent vector store")
            return True
        except Exception as exc:
            logger.info(f"ChromaDB unavailable, using LocalNumpyVectorStore ({exc})")
            self._chroma_collection = None
            return False

    def _load_numpy_store(self) -> None:
        if self._numpy_meta_path.exists() and self._numpy_emb_path.exists():
            try:
                data = json.loads(self._numpy_meta_path.read_text(encoding="utf-8"))
                self._ids = data.get("ids", [])
                self._texts = data.get("texts", [])
                self._metadatas = data.get("metadatas", [])
                self._embeddings = np.load(str(self._numpy_emb_path))
                return
            except Exception as exc:
                logger.warning(f"Failed loading NumPy vector store, starting fresh: {exc}")
        self._ids, self._texts, self._metadatas = [], [], []
        self._embeddings = None

    def _save_numpy_store(self) -> None:
        self._numpy_meta_path.write_text(
            json.dumps({"ids": self._ids, "texts": self._texts, "metadatas": self._metadatas}, ensure_ascii=False),
            encoding="utf-8",
        )
        if self._embeddings is not None and len(self._ids) > 0:
            np.save(str(self._numpy_emb_path), self._embeddings)
        elif self._numpy_emb_path.exists():
            self._numpy_emb_path.unlink()

    def add_chunks(self, ids: List[str], texts: List[str], embeddings: np.ndarray, metadatas: List[Dict[str, Any]]) -> None:
        if not ids:
            return

        if self._chroma_collection is not None:
            clean_metas = []
            for m in metadatas:
                clean_metas.append({k: v for k, v in m.items() if isinstance(v, (str, int, float, bool))})
            self._chroma_collection.upsert(
                ids=ids,
                documents=texts,
                embeddings=embeddings.tolist(),
                metadatas=clean_metas,
            )
            return

        # Local NumPy fallback
        existing_idx = {cid: i for i, cid in enumerate(self._ids)}
        new_ids, new_texts, new_metas, new_vecs = [], [], [], []
        for idx, cid in enumerate(ids):
            if cid in existing_idx:
                pos = existing_idx[cid]
                self._texts[pos] = texts[idx]
                self._metadatas[pos] = metadatas[idx]
                if self._embeddings is not None:
                    self._embeddings[pos] = embeddings[idx]
            else:
                new_ids.append(cid)
                new_texts.append(texts[idx])
                new_metas.append(metadatas[idx])
                new_vecs.append(embeddings[idx])

        if new_ids:
            self._ids.extend(new_ids)
            self._texts.extend(new_texts)
            self._metadatas.extend(new_metas)
            arr = np.asarray(new_vecs, dtype=np.float32)
            self._embeddings = arr if self._embeddings is None else np.vstack([self._embeddings, arr])
        self._save_numpy_store()

    def delete_document(self, document_id: str) -> None:
        if self._chroma_collection is not None:
            self._chroma_collection.delete(where={"document_id": document_id})
            return

        keep = [i for i, m in enumerate(self._metadatas) if m.get("document_id") != document_id]
        if len(keep) == len(self._ids):
            return
        self._ids = [self._ids[i] for i in keep]
        self._texts = [self._texts[i] for i in keep]
        self._metadatas = [self._metadatas[i] for i in keep]
        self._embeddings = self._embeddings[keep] if (self._embeddings is not None and keep) else None
        self._save_numpy_store()

    def delete_chunks(self, chunk_ids: List[str]) -> None:
        ids_to_delete = set(chunk_ids)
        if not ids_to_delete:
            return
        if self._chroma_collection is not None:
            self._chroma_collection.delete(ids=list(ids_to_delete))
            return

        keep = [i for i, chunk_id in enumerate(self._ids) if chunk_id not in ids_to_delete]
        if len(keep) == len(self._ids):
            return
        self._ids = [self._ids[i] for i in keep]
        self._texts = [self._texts[i] for i in keep]
        self._metadatas = [self._metadatas[i] for i in keep]
        self._embeddings = self._embeddings[keep] if (self._embeddings is not None and keep) else None
        self._save_numpy_store()

    def document_chunk_ids(self, document_id: str) -> set[str]:
        if self._chroma_collection is not None:
            records = self._chroma_collection.get(
                where={"document_id": document_id},
                include=["metadatas"],
            )
            return set(records.get("ids", []))
        return {
            chunk_id
            for chunk_id, metadata in zip(self._ids, self._metadatas)
            if metadata.get("document_id") == document_id
        }

    def document_ids(self) -> set[str]:
        if self._chroma_collection is not None:
            records = self._chroma_collection.get(include=["metadatas"])
            metadatas = records.get("metadatas", [])
        else:
            metadatas = self._metadatas
        return {
            str(metadata["document_id"])
            for metadata in metadatas
            if metadata and metadata.get("document_id")
        }

    def search(
        self,
        query_embedding: np.ndarray,
        top_k: int = 5,
        doc_ids: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        if self._chroma_collection is not None:
            where = {"document_id": {"$in": doc_ids}} if doc_ids else None
            count = self._chroma_collection.count()
            if count == 0:
                return []
            res = self._chroma_collection.query(
                query_embeddings=[query_embedding.tolist()],
                n_results=min(top_k, count),
                where=where,
            )
            results: List[Dict[str, Any]] = []
            ids = res.get("ids", [[]])[0]
            docs = res.get("documents", [[]])[0]
            metas = res.get("metadatas", [[]])[0]
            dists = res.get("distances", [[]])[0]
            for cid, txt, meta, dist in zip(ids, docs, metas, dists):
                score = max(0.0, 1.0 - float(dist))
                results.append({"id": cid, "content": txt, "metadata": meta or {}, "score": score})
            return results

        if self._embeddings is None or len(self._ids) == 0:
            return []

        valid_indices = [
            i
            for i, m in enumerate(self._metadatas)
            if (not doc_ids or m.get("document_id") in doc_ids)
        ]
        if not valid_indices:
            return []

        sub_embs = self._embeddings[valid_indices]
        scores = np.dot(sub_embs, query_embedding.astype(np.float32))
        top_local = np.argsort(-scores)[:top_k]
        results = []
        for local_i in top_local:
            orig_i = valid_indices[int(local_i)]
            results.append(
                {
                    "id": self._ids[orig_i],
                    "content": self._texts[orig_i],
                    "metadata": self._metadatas[orig_i],
                    "score": float(scores[int(local_i)]),
                }
            )
        return results

    def count(self) -> int:
        if self._chroma_collection is not None:
            return int(self._chroma_collection.count())
        return len(self._ids)
