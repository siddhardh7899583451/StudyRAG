"""LM Studio LLM client with an honest, transparent extractive fallback."""
from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, TypeVar

import httpx

from app.core.logging import get_logger

logger = get_logger(__name__)

T = TypeVar("T")
TRUNCATION_NOTICE = (
    "\n\n*(Response condensed due to length limit — ask about a specific topic for deeper detail.)*"
)


class LLMConnectionError(Exception):
    """LM Studio cannot be reached at its configured URL."""

    def __init__(self) -> None:
        super().__init__("LM Studio server is unreachable at configured base URL.")


class LLMModelNotLoadedError(Exception):
    """LM Studio is available but has no usable model loaded."""

    def __init__(self) -> None:
        super().__init__("LM Studio is running, but no model is loaded.")


class LLMTimeoutError(Exception):
    """Local inference exceeded its response timeout."""

    def __init__(self, timeout: float) -> None:
        super().__init__(f"Local model timed out after {timeout:g}s while processing context.")


class LLMWriteTimeoutError(Exception):
    """The prompt could not be sent to LM Studio within the write deadline."""

    def __init__(self, timeout: float) -> None:
        super().__init__(f"Local model write timed out after {timeout:g}s while sending context.")


class LLMPoolTimeoutError(Exception):
    """A local HTTP connection could not be acquired within the pool deadline."""

    def __init__(self, timeout: float) -> None:
        super().__init__(f"Local model connection pool timed out after {timeout:g}s.")


class LLMBusyError(Exception):
    """Another request currently owns the local inference slot."""

    def __init__(self) -> None:
        super().__init__("Local model is currently generating another response. Please wait.")


@dataclass
class LLMResponse:
    text: str
    mode: str  # "lm_studio" | "extractive_fallback"
    model: str
    tokens_used: int = 0
    lm_studio_available: bool = False
    finish_reason: Optional[str] = None
    fallback_reason: Optional[str] = None


class LocalLLMClient:
    """Connects to LM Studio; never fakes LLM output when unavailable."""

    def __init__(
        self,
        base_url: str = "http://localhost:1234/v1",
        model: str = "qwen2.5-1.5b-instruct",
        timeout: Optional[float] = None,
        *,
        connect_timeout: float = 5.0,
        read_timeout: Optional[float] = None,
        stream_read_timeout: float = 30.0,
        write_timeout: float = 10.0,
        pool_timeout: float = 5.0,
        acquire_timeout: float = 5.0,
        max_tokens: int = 768,
        temperature: float = 0.2,
        seed: int = 42,
        max_prompt_tokens: int = 3072,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.connect_timeout = connect_timeout
        self.read_timeout = (
            read_timeout if read_timeout is not None else (timeout if timeout is not None else 120.0)
        )
        self.timeout = self.read_timeout
        self.stream_read_timeout = stream_read_timeout
        self.write_timeout = write_timeout
        self.pool_timeout = pool_timeout
        self.acquire_timeout = acquire_timeout
        self.max_tokens = min(1024, max(1, max_tokens))
        self.temperature = temperature
        self.seed = seed
        self.max_prompt_tokens = min(3072, max(1, max_prompt_tokens))
        self.max_retries = 0
        self._inference_semaphore = asyncio.Semaphore(1)

    def _http_timeout(self, *, streaming: bool = False) -> httpx.Timeout:
        return httpx.Timeout(
            connect=self.connect_timeout,
            read=self.stream_read_timeout if streaming else self.read_timeout,
            write=self.write_timeout,
            pool=self.pool_timeout,
        )

    def _http_transport(self) -> httpx.HTTPTransport:
        return httpx.HTTPTransport(retries=self.max_retries)

    def check_health(self) -> Dict[str, Any]:
        try:
            with httpx.Client(timeout=2.0, transport=self._http_transport()) as client:
                resp = client.get(f"{self.base_url}/models")
                resp.raise_for_status()
                payload = resp.json()
                model_data = payload.get("data", []) if isinstance(payload, dict) else []
                models = [
                    str(model["id"])
                    for model in model_data
                    if isinstance(model, dict) and model.get("id")
                ]
                active_model = self.model if self.model in models else (models[0] if models else None)
                return {
                    "available": bool(models),
                    "reachable": True,
                    "model_loaded": bool(models),
                    "configured_model_loaded": self.model in models,
                    "models": models,
                    "active_model_id": active_model,
                    "configured_model": self.model,
                    "error": None if models else str(LLMModelNotLoadedError()),
                }
        except httpx.HTTPStatusError as exc:
            model_not_loaded = exc.response.status_code in {404, 503}
            return {
                "available": False,
                "reachable": True,
                "model_loaded": False,
                "configured_model_loaded": False,
                "models": [],
                "active_model_id": None,
                "configured_model": self.model,
                "error": str(LLMModelNotLoadedError()) if model_not_loaded else f"LM Studio returned HTTP {exc.response.status_code}.",
            }
        except httpx.ConnectError:
            return self._unreachable_health()
        except (httpx.HTTPError, ValueError) as exc:
            return {
                "available": False,
                "reachable": False,
                "model_loaded": False,
                "configured_model_loaded": False,
                "models": [],
                "active_model_id": None,
                "configured_model": self.model,
                "error": str(exc),
            }

    def _unreachable_health(self) -> Dict[str, Any]:
        return {
            "available": False,
            "reachable": False,
            "model_loaded": False,
            "configured_model_loaded": False,
            "models": [],
            "active_model_id": None,
            "configured_model": self.model,
            "error": str(LLMConnectionError()),
        }

    async def run_serialized(self, operation: Callable[[], T]) -> T:
        try:
            await asyncio.wait_for(self._inference_semaphore.acquire(), timeout=self.acquire_timeout)
        except asyncio.TimeoutError:
            raise LLMBusyError() from None

        worker = asyncio.create_task(asyncio.to_thread(operation))

        def release_slot(task: "asyncio.Task[T]") -> None:
            try:
                if not task.cancelled():
                    task.exception()
            finally:
                self._inference_semaphore.release()

        worker.add_done_callback(release_slot)
        try:
            return await asyncio.shield(worker)
        except asyncio.CancelledError:
            raise

    @staticmethod
    def estimate_tokens(text: str) -> int:
        return (len(text) + 3) // 4

    @staticmethod
    def _truncate_text(text: str, max_chars: int) -> str:
        if max_chars <= 0:
            return ""
        if len(text) <= max_chars:
            return text
        if max_chars <= 3:
            return text[-max_chars:]
        prefix_chars = max_chars // 3
        suffix_chars = max_chars - prefix_chars - 3
        return f"{text[:prefix_chars]}...{text[-suffix_chars:]}"

    def _fit_messages(
        self,
        system_prompt: str,
        user_prompt: str,
        history: Optional[List[Dict[str, str]]],
        context_blocks: Optional[List[str]],
    ) -> tuple[List[Dict[str, str]], int, int]:
        blocks = list(context_blocks or [])
        chat_history = [dict(message) for message in history or []]

        def estimated_tokens() -> int:
            messages = [{"content": system_prompt}, *chat_history, {"content": user_prompt}]
            content_tokens = sum(
                self.estimate_tokens(str(message.get("content", "")))
                for message in messages
            )
            # Conservative fixed allowance for ChatML-style role/formatting overhead.
            fixed_overhead = 64 if self.max_prompt_tokens >= 128 else 16
            return content_tokens + (12 * len(messages)) + fixed_overhead

        while estimated_tokens() > self.max_prompt_tokens and blocks:
            lowest_ranked = blocks.pop()
            if lowest_ranked:
                user_prompt = user_prompt.replace(lowest_ranked, "", 1)

        while estimated_tokens() > self.max_prompt_tokens and chat_history:
            chat_history.pop(0)

        if estimated_tokens() > self.max_prompt_tokens:
            chat_history.clear()
            fixed_tokens = (
                self.estimate_tokens(system_prompt)
                + (64 if self.max_prompt_tokens >= 128 else 16)
                + 24
            )
            if fixed_tokens >= self.max_prompt_tokens:
                reserved_overhead = 40 if self.max_prompt_tokens < 128 else 88
                available_system_chars = max(
                    0,
                    ((self.max_prompt_tokens - reserved_overhead) * 4),
                )
                system_prompt = self._truncate_text(system_prompt, available_system_chars)
                fixed_tokens = self.estimate_tokens(system_prompt) + reserved_overhead
            available_user_tokens = max(0, self.max_prompt_tokens - fixed_tokens)
            user_prompt = self._truncate_text(user_prompt, available_user_tokens * 4)

            while estimated_tokens() > self.max_prompt_tokens and len(user_prompt) > 0:
                user_prompt = self._truncate_text(
                    user_prompt,
                    max(0, int(len(user_prompt) * 0.75)),
                )

        messages = [{"role": "system", "content": system_prompt}, *chat_history]
        messages.append({"role": "user", "content": user_prompt})
        return messages, estimated_tokens(), len(blocks)

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        evidence_chunks: List[Dict[str, Any]],
        history: Optional[List[Dict[str, str]]] = None,
        context_blocks: Optional[List[str]] = None,
    ) -> LLMResponse:
        if re.search(r"\b(everything|from the start|from start|summarize all|overview)\b", user_prompt, re.IGNORECASE):
            system_prompt += (
                f"\nFor this broad overview, start with a 3–5 bullet high-level roadmap, then summarize "
                f"the key points concisely within the {self.max_tokens}-token response budget."
            )

        messages, prompt_tokens_est, chunks_used = self._fit_messages(
            system_prompt,
            user_prompt,
            history,
            context_blocks,
        )
        if context_blocks is None:
            chunks_used = len(evidence_chunks)

        started = time.perf_counter()
        try:
            with httpx.Client(
                timeout=self._http_timeout(),
                transport=self._http_transport(),
            ) as client:
                resp = client.post(
                    f"{self.base_url}/chat/completions",
                    json={
                        "model": self.model,
                        "messages": messages,
                        "stream": False,
                        "max_tokens": self.max_tokens,
                        "temperature": self.temperature,
                        "seed": self.seed,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                choices = data.get("choices", [])
                choice = choices[0] if choices and isinstance(choices[0], dict) else {}
                content = (choice.get("message", {}).get("content") or "").strip()
                finish_reason = choice.get("finish_reason")
                if content:
                    usage = data.get("usage", {})
                    tokens = int(usage.get("total_tokens", 0))
                    if finish_reason == "length":
                        content += TRUNCATION_NOTICE
                    latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
                    self._log_inference(
                        prompt_tokens_est,
                        chunks_used,
                        latency_ms,
                        finish_reason,
                        None,
                    )
                    return LLMResponse(
                        text=content,
                        mode="lm_studio",
                        model=self.model,
                        tokens_used=tokens,
                        lm_studio_available=True,
                        finish_reason=finish_reason,
                    )
                fallback_reason = "LM Studio returned an empty response."
        except httpx.ConnectError:
            fallback_reason = str(LLMConnectionError())
        except httpx.HTTPStatusError as exc:
            fallback_reason = (
                str(LLMModelNotLoadedError())
                if exc.response.status_code in {404, 503}
                else f"LM Studio returned HTTP {exc.response.status_code}."
            )
        except httpx.ReadTimeout:
            fallback_reason = str(LLMTimeoutError(self.read_timeout))
        except httpx.WriteTimeout:
            fallback_reason = str(LLMWriteTimeoutError(self.write_timeout))
        except httpx.PoolTimeout:
            fallback_reason = str(LLMPoolTimeoutError(self.pool_timeout))
        except httpx.TimeoutException:
            fallback_reason = str(LLMTimeoutError(self.read_timeout))
        except (httpx.HTTPError, ValueError, TypeError, IndexError, KeyError, AttributeError) as exc:
            fallback_reason = f"LM Studio request failed ({type(exc).__name__})."

        latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
        self._log_inference(
            prompt_tokens_est,
            chunks_used,
            latency_ms,
            None,
            fallback_reason,
        )
        return self._extractive_fallback(evidence_chunks, reason=fallback_reason)

    def _log_inference(
        self,
        prompt_tokens_est: int,
        chunks_used: int,
        latency_ms: float,
        finish_reason: Optional[str],
        fallback_reason: Optional[str],
    ) -> None:
        logger.info(
            "LM Studio inference completed",
            extra={
                "structured_data": {
                    "model_id": self.model,
                    "prompt_tokens_est": prompt_tokens_est,
                    "chunks_used": chunks_used,
                    "latency_ms": latency_ms,
                    "finish_reason": finish_reason,
                    "fallback_reason": fallback_reason,
                }
            },
        )

    def _extractive_fallback(
        self,
        evidence_chunks: List[Dict[str, Any]],
        reason: str = "LM Studio is unavailable.",
    ) -> LLMResponse:
        if not evidence_chunks:
            return LLMResponse(
                text=f"[Extractive Fallback Mode — {reason}] "
                "No supporting passages were found in your uploaded documents for this question.",
                mode="extractive_fallback",
                model="none (extractive)",
                tokens_used=0,
                lm_studio_available=False,
                fallback_reason=reason,
            )

        lines = [
            f"[Extractive Fallback Mode — {reason} Showing verified retrieved evidence:]"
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
            fallback_reason=reason,
        )
