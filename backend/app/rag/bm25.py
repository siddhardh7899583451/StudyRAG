"""BM25Okapi keyword retriever with local persistence and document filtering."""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional


TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")


def tokenize(text: str) -> List[str]:
    return [t.lower() for t in TOKEN_RE.findall(text)]


class BM25Index:
    """Zero-dependency BM25Okapi keyword index."""

    def __init__(self, persist_dir: Path, k1: float = 1.5, b: float = 0.75):
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.persist_dir / "bm25_index.json"
        self.k1 = k1
        self.b = b
        self.docs: List[Dict[str, Any]] = []
        self._doc_freqs: Counter[str] = Counter()
        self._doc_lens: List[int] = []
        self._avgdl: float = 0.0
        self._tokenized: List[Counter[str]] = []
        self._load()

    def _load(self) -> None:
        if self.index_path.exists():
            try:
                self.docs = json.loads(self.index_path.read_text(encoding="utf-8"))
                self._rebuild_stats()
            except Exception:
                self.docs = []

    def _save(self) -> None:
        self.index_path.write_text(json.dumps(self.docs, ensure_ascii=False), encoding="utf-8")

    def _rebuild_stats(self) -> None:
        self._doc_freqs = Counter()
        self._doc_lens = []
        self._tokenized = []
        for d in self.docs:
            toks = tokenize(d["content"])
            tf = Counter(toks)
            self._tokenized.append(tf)
            self._doc_lens.append(len(toks))
            for term in tf.keys():
                self._doc_freqs[term] += 1
        self._avgdl = (sum(self._doc_lens) / len(self._doc_lens)) if self._doc_lens else 0.0

    def add_chunks(self, chunks: List[Dict[str, Any]]) -> None:
        if not chunks:
            return
        existing = {d["id"]: i for i, d in enumerate(self.docs)}
        for ch in chunks:
            entry = {
                "id": ch["id"],
                "content": ch["content"],
                "metadata": ch.get("metadata", {}),
            }
            if ch["id"] in existing:
                self.docs[existing[ch["id"]]] = entry
            else:
                self.docs.append(entry)
        self._rebuild_stats()
        self._save()

    def delete_document(self, document_id: str) -> None:
        before = len(self.docs)
        self.docs = [d for d in self.docs if d.get("metadata", {}).get("document_id") != document_id]
        if len(self.docs) != before:
            self._rebuild_stats()
            self._save()

    def delete_chunks(self, chunk_ids: List[str]) -> None:
        ids_to_delete = set(chunk_ids)
        if not ids_to_delete:
            return
        before = len(self.docs)
        self.docs = [doc for doc in self.docs if doc.get("id") not in ids_to_delete]
        if len(self.docs) != before:
            self._rebuild_stats()
            self._save()

    def document_chunk_ids(self, document_id: str) -> set[str]:
        return {
            str(doc["id"])
            for doc in self.docs
            if doc.get("metadata", {}).get("document_id") == document_id
        }

    def document_ids(self) -> set[str]:
        return {
            str(doc["metadata"]["document_id"])
            for doc in self.docs
            if doc.get("metadata", {}).get("document_id")
        }

    def search(self, query: str, top_k: int = 5, doc_ids: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        if not self.docs:
            return []
        q_tokens = tokenize(query)
        if not q_tokens:
            return []

        n_docs = len(self.docs)
        scored: List[tuple[float, int]] = []
        avgdl = self._avgdl if self._avgdl > 0 else 1.0

        for idx, doc in enumerate(self.docs):
            if doc_ids and doc.get("metadata", {}).get("document_id") not in doc_ids:
                continue
            tf_map = self._tokenized[idx]
            dl = self._doc_lens[idx]
            score = 0.0
            for term in q_tokens:
                tf = tf_map.get(term, 0)
                if tf == 0:
                    continue
                df = self._doc_freqs.get(term, 0)
                idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
                denom = tf + self.k1 * (1.0 - self.b + self.b * (dl / avgdl))
                score += idf * ((tf * (self.k1 + 1.0)) / max(denom, 1e-9))
            if score > 0:
                scored.append((score, idx))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [
            {
                "id": self.docs[idx]["id"],
                "content": self.docs[idx]["content"],
                "metadata": self.docs[idx]["metadata"],
                "score": float(score),
            }
            for score, idx in scored[:top_k]
        ]
