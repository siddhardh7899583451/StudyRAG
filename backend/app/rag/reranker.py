"""Optional CrossEncoder reranker with lightweight lexical-overlap rerank fallback."""
from __future__ import annotations

import re
from typing import Any, Dict, List

from app.core.logging import get_logger

logger = get_logger(__name__)
TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")


class Reranker:
    def __init__(self, model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2", enabled: bool = False):
        self.model_name = model_name
        self.enabled = enabled
        self._cross_encoder = None
        if enabled:
            self._try_load()

    def _try_load(self) -> None:
        try:
            from sentence_transformers import CrossEncoder  # type: ignore

            self._cross_encoder = CrossEncoder(self.model_name)
            logger.info(f"Loaded CrossEncoder reranker: {self.model_name}")
        except Exception as exc:
            logger.info(f"CrossEncoder unavailable, using lightweight phrase-overlap reranker ({exc})")
            self._cross_encoder = None

    def rerank(self, query: str, candidates: List[Dict[str, Any]], top_k: int = 5) -> List[Dict[str, Any]]:
        if not candidates:
            return []

        if self._cross_encoder is not None:
            pairs = [(query, c["content"]) for c in candidates]
            scores = self._cross_encoder.predict(pairs)
            rescored = [{**c, "rerank_score": float(s)} for c, s in zip(candidates, scores)]
            rescored.sort(key=lambda x: x["rerank_score"], reverse=True)
            return rescored[:top_k]

        # Lightweight deterministic reranker: exact phrase + token coverage + base retrieval score
        q_tokens = [t.lower() for t in TOKEN_RE.findall(query) if len(t) > 2]
        q_set = set(q_tokens)
        q_lower = query.lower().strip()
        rescored = []
        for c in candidates:
            text_lower = c["content"].lower()
            c_tokens = set(t.lower() for t in TOKEN_RE.findall(text_lower))
            overlap = len(q_set & c_tokens) / max(1, len(q_set))
            phrase_bonus = 0.25 if q_lower in text_lower else 0.0
            base = float(c.get("rrf_score", c.get("score", 0.0)))
            rerank_score = base + 0.6 * overlap + phrase_bonus
            rescored.append({**c, "rerank_score": round(rerank_score, 4)})
        rescored.sort(key=lambda x: x["rerank_score"], reverse=True)
        return rescored[:top_k]
