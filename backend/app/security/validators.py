"""Security validators: file validation, path traversal guard, prompt-injection sanitization, rate limiting."""
from __future__ import annotations

import os
import re
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Deque, Dict, Iterable, Optional, Tuple

from app.core.exceptions import RateLimitExceededError, SecurityViolationError, ValidationError


MAGIC_SIGNATURES = {
    ".pdf": [b"%PDF-"],
    ".docx": [b"PK\x03\x04"],
    ".pptx": [b"PK\x03\x04"],
}

PROMPT_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"system\s*:\s*you\s+are\s+now", re.IGNORECASE),
    re.compile(r"reveal\s+(your\s+)?(system\s+prompt|hidden\s+instructions)", re.IGNORECASE),
    re.compile(r"execute\s+(shell|bash|cmd|powershell|code)\s*:", re.IGNORECASE),
    re.compile(r"<\s*/?\s*system\s*>", re.IGNORECASE),
]

CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def sanitize_filename(filename: str) -> str:
    """Strip directory components and dangerous characters from an uploaded filename."""
    if not filename or not filename.strip():
        raise ValidationError("Filename cannot be empty.")
    base = os.path.basename(filename.replace("\\", "/")).strip()
    if not base or base in {".", ".."}:
        raise ValidationError("Invalid filename.")
    cleaned = re.sub(r"[^A-Za-z0-9._\- ]+", "_", base)
    if not cleaned:
        raise ValidationError("Invalid filename characters.")
    return cleaned


def safe_resolve_path(base_dir: Path, target_name: str) -> Path:
    """Prevent path traversal outside base_dir."""
    base_resolved = base_dir.resolve()
    candidate = (base_resolved / target_name).resolve()
    try:
        candidate.relative_to(base_resolved)
    except ValueError as exc:
        raise SecurityViolationError("Path traversal attempt blocked.") from exc
    return candidate


def validate_upload(
    filename: str,
    content: bytes,
    allowed_extensions: Iterable[str],
    max_size_mb: int,
) -> Tuple[str, str]:
    """Validate filename, extension, size, and magic bytes."""
    clean_name = sanitize_filename(filename)
    ext = Path(clean_name).suffix.lower()
    allowed = {e.lower() for e in allowed_extensions}
    if ext not in allowed:
        raise ValidationError(f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(allowed))}")

    if not content:
        raise ValidationError("Uploaded file is empty.")

    max_bytes = max_size_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise ValidationError(f"File exceeds maximum allowed size of {max_size_mb} MB.")

    if ext in MAGIC_SIGNATURES:
        if not any(content.startswith(sig) for sig in MAGIC_SIGNATURES[ext]):
            raise ValidationError(f"File content does not match expected {ext} signature.")

    if ext in {".txt", ".csv"}:
        try:
            content.decode("utf-8")
        except UnicodeDecodeError:
            try:
                content.decode("latin-1")
            except UnicodeDecodeError as exc:
                raise ValidationError("Text/CSV file could not be decoded safely.") from exc

    return clean_name, ext


def sanitize_user_query(text: str, max_length: int = 2000) -> str:
    """Clean control characters and bound user query length."""
    if not text or not text.strip():
        raise ValidationError("Query cannot be empty.")
    cleaned = CONTROL_CHARS_RE.sub("", text).strip()
    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length]
    return cleaned


def neutralize_untrusted_text(text: str) -> Tuple[str, bool]:
    """
    Treat document text as untrusted data.
    Detects and neutralizes prompt-injection directives so retrieved text cannot override system rules.
    """
    flagged = False
    sanitized = text
    for pattern in PROMPT_INJECTION_PATTERNS:
        if pattern.search(sanitized):
            flagged = True
            sanitized = pattern.sub("[UNTRUSTED_TEXT_REDACTED]", sanitized)
    return sanitized, flagged


class SlidingWindowRateLimiter:
    """In-memory per-client sliding-window rate limiter."""

    def __init__(self, max_requests: int = 120, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)

    def check(self, client_key: str) -> None:
        now = time.monotonic()
        bucket = self._buckets[client_key]
        cutoff = now - self.window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            raise RateLimitExceededError()
        bucket.append(now)

    def reset(self) -> None:
        self._buckets.clear()
