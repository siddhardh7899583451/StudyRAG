"""Local Ollama LLM client with honest, transparent extractive fallback."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import httpx

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class LLMResponse:
    text: str
    mode: str  # "ollama" | "extractive_fallback"
    model: str
    tokens_used: int = 0
    ollama_available: bool = False


class LocalLLMClient:
    """Connects to local Ollama; never fakes LLM output when unavailable."""

    def __init__(self, base_url: str = "http://localhost:11434", model: str = "qwen2.5:1.5b", timeout: int = 45):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def check_health(self) -> Dict[str, Any]:
        try:
            with httpx.Client(timeout=2.5) as client:
                resp = client.get(f"{self.base_url}/api/tags")
                if resp.status_code == 200:
                    models = [m.get("name") for m in resp.json().get("models", [])]
                    return {"available": True, "models": models, "configured_model": self.model}
        except Exception:
            pass
        return {"available": False, "models": [], "configured_model": self.model}

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        evidence_chunks: List[Dict[str, Any]],
        history: Optional[List[Dict[str, str]]] = None,
    ) -> LLMResponse:
        messages = [{"role": "system", "content": system_prompt}]
        if history:
            messages.extend(history)
        messages.append({"role": "user", "content": user_prompt})

        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(
                    f"{self.base_url}/api/chat",
                    json={"model": self.model, "messages": messages, "stream": False},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    content = (data.get("message", {}).get("content") or "").strip()
                    if content:
                        tokens = int(data.get("eval_count", 0)) + int(data.get("prompt_eval_count", 0))
                        return LLMResponse(
                            text=content,
                            mode="ollama",
                            model=self.model,
                            tokens_used=tokens,
                            ollama_available=True,
                        )
        except Exception as exc:
            logger.info(f"Ollama unavailable, activating honest extractive fallback ({exc})")

        return self._extractive_fallback(evidence_chunks)

    def _extractive_fallback(self, evidence_chunks: List[Dict[str, Any]]) -> LLMResponse:
        if not evidence_chunks:
            return LLMResponse(
                text=(
                    "[Extractive Fallback Mode — Local LLM unavailable] "
                    "No supporting passages were found in your uploaded documents for this question."
                ),
                mode="extractive_fallback",
                model="none (extractive)",
                tokens_used=0,
                ollama_available=False,
            )

        lines = [
            "[Extractive Fallback Mode — Local LLM (Ollama) is not running. Showing verified retrieved evidence:]"
        ]
        for idx, ch in enumerate(evidence_chunks[:3], start=1):
            meta = ch.get("metadata", {})
            fname = meta.get("filename", "Document")
            page = meta.get("page_number", 1)
            snippet = ch["content"].strip().replace("\n", " ")
            if len(snippet) > 360:
                snippet = snippet[:357] + "..."
            lines.append(f"{idx}. ({fname}, Page {page}): {snippet}")

        return LLMResponse(
            text="\n\n".join(lines),
            mode="extractive_fallback",
            model="none (extractive)",
            tokens_used=0,
            ollama_available=False,
        )
