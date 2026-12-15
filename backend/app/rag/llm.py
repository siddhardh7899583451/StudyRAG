"""LM Studio LLM client with an honest, transparent extractive fallback."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import httpx

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class LLMResponse:
    text: str
    mode: str  # "lm_studio" | "extractive_fallback"
    model: str
    tokens_used: int = 0
    lm_studio_available: bool = False


class LocalLLMClient:
    """Connects to LM Studio; never fakes LLM output when unavailable."""

    def __init__(
        self,
        base_url: str = "http://localhost:1234/v1",
        model: str = "qwen2.5-1.5b-instruct",
        timeout: int = 45,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def check_health(self) -> Dict[str, Any]:
        try:
            with httpx.Client(timeout=2.5) as client:
                resp = client.get(f"{self.base_url}/models")
                resp.raise_for_status()
                models = [m["id"] for m in resp.json().get("data", []) if m.get("id")]
                return {
                    "available": True,
                    "models": models,
                    "configured_model": self.model,
                    "error": None,
                }
        except (httpx.HTTPError, ValueError) as exc:
            return {
                "available": False,
                "models": [],
                "configured_model": self.model,
                "error": str(exc),
            }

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
                    f"{self.base_url}/chat/completions",
                    json={"model": self.model, "messages": messages, "stream": False},
                )
                resp.raise_for_status()
                data = resp.json()
                choices = data.get("choices", [])
                content = (choices[0].get("message", {}).get("content") or "").strip() if choices else ""
                if content:
                    usage = data.get("usage", {})
                    tokens = int(usage.get("total_tokens", 0))
                    return LLMResponse(
                        text=content,
                        mode="lm_studio",
                        model=self.model,
                        tokens_used=tokens,
                        lm_studio_available=True,
                    )
        except (httpx.HTTPError, ValueError, TypeError, IndexError, KeyError) as exc:
            logger.info(f"LM Studio unavailable, activating honest extractive fallback ({exc})")

        return self._extractive_fallback(evidence_chunks)

    def _extractive_fallback(self, evidence_chunks: List[Dict[str, Any]]) -> LLMResponse:
        if not evidence_chunks:
            return LLMResponse(
                text="[Extractive Fallback Mode — LM Studio is unavailable] "
                "No supporting passages were found in your uploaded documents for this question.",
                mode="extractive_fallback",
                model="none (extractive)",
                tokens_used=0,
                lm_studio_available=False,
            )

        lines = [
            "[Extractive Fallback Mode — LM Studio is not running. Showing verified retrieved evidence:]"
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
            lm_studio_available=False,
        )
