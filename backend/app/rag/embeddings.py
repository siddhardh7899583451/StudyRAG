"""CPU-friendly embedding provider using all-MiniLM-L6-v2 with deterministic offline NumPy fallback."""
from __future__ import annotations

import hashlib
import re
from typing import List

import numpy as np

from app.core.logging import get_logger

logger = get_logger(__name__)
TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")


class EmbeddingProvider:
    """Produces L2-normalized dense vectors for semantic retrieval."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2", device: str = "cpu", dim: int = 384):
        self.model_name = model_name
        self.device = device
        self.dim = dim
        self._st_model = None
        self.backend = "numpy_hash_fallback"
        self._try_load_sentence_transformer()

    def _try_load_sentence_transformer(self) -> None:
        try:
            from sentence_transformers import SentenceTransformer  # type: ignore

            self._st_model = SentenceTransformer(self.model_name, device=self.device)
            self.backend = f"sentence_transformers:{self.model_name}"
            logger.info(f"Loaded SentenceTransformer model {self.model_name} on {self.device}")
        except Exception as exc:
            logger.info(f"Using lightweight deterministic NumPy embedding fallback ({exc})")
            self._st_model = None

    def embed(self, texts: List[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)

        if self._st_model is not None:
            vecs = self._st_model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
            return np.asarray(vecs, dtype=np.float32)

        return self._fallback_embed(texts)

    def _fallback_embed(self, texts: List[str]) -> np.ndarray:
        """
        Deterministic 384-d hashed unigram + bigram + char-3gram embedding.
        Enables zero-cost offline semantic similarity testing without downloading weights.
        """
        matrix = np.zeros((len(texts), self.dim), dtype=np.float32)
        for row_idx, text in enumerate(texts):
            tokens = [t.lower() for t in TOKEN_RE.findall(text)]
            if not tokens:
                continue
            features: List[tuple[str, float]] = []
            for tok in tokens:
                features.append((f"w:{tok}", 1.5))
                if len(tok) >= 4:
                    for i in range(len(tok) - 2):
                        features.append((f"c:{tok[i:i+3]}", 0.45))
            for i in range(len(tokens) - 1):
                features.append((f"b:{tokens[i]}_{tokens[i+1]}", 1.2))

            for feat, weight in features:
                digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
                val = int.from_bytes(digest, "little")
                bucket = val % self.dim
                sign = 1.0 if ((val >> 16) & 1) == 0 else -1.0
                matrix[row_idx, bucket] += sign * weight

            norm = float(np.linalg.norm(matrix[row_idx]))
            if norm > 1e-9:
                matrix[row_idx] /= norm
        return matrix
