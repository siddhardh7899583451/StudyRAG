"""Central configuration management for StudyRAG (100% local & free)."""
from __future__ import annotations

import os
from pathlib import Path
from typing import List
from pydantic import BaseModel, Field, field_validator


BASE_DIR = Path(__file__).resolve().parents[3]  # StudyRAG/


def _resolve_project_path(value: str | None, default: Path) -> Path:
    path = Path(value).expanduser() if value else default
    if not path.is_absolute():
        path = BASE_DIR / path
    return path.resolve()


def _clean_env_value(raw_value: str) -> str:
    value = raw_value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1]
    for index, char in enumerate(value):
        if char == "#" and index > 0 and value[index - 1].isspace():
            value = value[:index].rstrip()
            break
    return value


def _parse_env_file(env_path: Path) -> None:
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        os.environ.setdefault(key.strip(), _clean_env_value(val))


_parse_env_file(BASE_DIR / ".env")


class Settings(BaseModel):
    app_name: str = Field(default_factory=lambda: os.getenv("APP_NAME", "StudyRAG"))
    app_env: str = Field(default_factory=lambda: os.getenv("APP_ENV", "development"))
    app_host: str = Field(default_factory=lambda: os.getenv("APP_HOST", "127.0.0.1"))
    app_port: int = Field(default_factory=lambda: int(os.getenv("APP_PORT", "8000")))
    log_level: str = Field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))

    storage_dir: Path = Field(
        default_factory=lambda: _resolve_project_path(os.getenv("STORAGE_DIR"), BASE_DIR / "storage")
    )
    upload_dir: Path = Field(
        default_factory=lambda: _resolve_project_path(os.getenv("UPLOAD_DIR"), BASE_DIR / "storage" / "uploads")
    )
    vector_dir: Path = Field(
        default_factory=lambda: _resolve_project_path(os.getenv("VECTOR_DIR"), BASE_DIR / "storage" / "vectors")
    )
    bm25_dir: Path = Field(
        default_factory=lambda: _resolve_project_path(os.getenv("BM25_DIR"), BASE_DIR / "storage" / "bm25")
    )
    db_path: Path = Field(
        default_factory=lambda: _resolve_project_path(
            os.getenv("DB_PATH"), BASE_DIR / "storage" / "db" / "studyrag.db"
        )
    )

    max_upload_size_mb: int = Field(default_factory=lambda: int(os.getenv("MAX_UPLOAD_SIZE_MB", "25")))
    allowed_extensions: List[str] = Field(
        default_factory=lambda: [
            ext.strip().lower()
            for ext in os.getenv("ALLOWED_EXTENSIONS", ".pdf,.docx,.txt,.csv,.pptx").split(",")
            if ext.strip()
        ]
    )
    rate_limit_requests: int = Field(default_factory=lambda: int(os.getenv("RATE_LIMIT_REQUESTS", "60")))
    rate_limit_window_seconds: int = Field(default_factory=lambda: int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60")))

    embedding_model: str = Field(default_factory=lambda: os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2"))
    embedding_device: str = Field(default_factory=lambda: os.getenv("EMBEDDING_DEVICE", "cpu"))
    vector_backend: str = Field(default_factory=lambda: os.getenv("VECTOR_BACKEND", "auto"))

    chunk_size: int = Field(default_factory=lambda: int(os.getenv("CHUNK_SIZE", "600")))
    chunk_overlap: int = Field(default_factory=lambda: int(os.getenv("CHUNK_OVERLAP", "100")))
    parent_chunk_size: int = Field(default_factory=lambda: int(os.getenv("PARENT_CHUNK_SIZE", "1200")))
    child_chunk_size: int = Field(default_factory=lambda: int(os.getenv("CHILD_CHUNK_SIZE", "300")))
    retrieval_top_k: int = Field(default_factory=lambda: int(os.getenv("RETRIEVAL_TOP_K", "5")))
    rrf_k: int = Field(default_factory=lambda: int(os.getenv("RRF_K", "60")))
    enable_reranker: bool = Field(default_factory=lambda: os.getenv("ENABLE_RERANKER", "false").lower() == "true")
    reranker_model: str = Field(default_factory=lambda: os.getenv("RERANKER_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2"))
    enable_context_compression: bool = Field(
        default_factory=lambda: os.getenv("ENABLE_CONTEXT_COMPRESSION", "true").lower() == "true"
    )

    lm_studio_base_url: str = Field(
        default_factory=lambda: os.getenv("LM_STUDIO_BASE_URL", "http://localhost:1234/v1")
    )
    lm_studio_model: str = Field(
        default_factory=lambda: os.getenv("LM_STUDIO_MODEL", "google/gemma-4-e4b")
    )
    lm_studio_timeout_seconds: int = Field(
        default_factory=lambda: int(os.getenv("LM_STUDIO_TIMEOUT_SECONDS", "120")),
        ge=1,
    )
    lm_studio_connect_timeout_seconds: float = Field(
        default_factory=lambda: float(os.getenv("LM_STUDIO_CONNECT_TIMEOUT_SECONDS", "5")),
        gt=0,
    )
    lm_studio_read_timeout_seconds: float = Field(
        default_factory=lambda: float(
            os.getenv("LM_STUDIO_READ_TIMEOUT_SECONDS", os.getenv("LM_STUDIO_TIMEOUT_SECONDS", "120"))
        ),
        gt=0,
    )
    lm_studio_stream_read_timeout_seconds: float = Field(
        default_factory=lambda: float(os.getenv("LM_STUDIO_STREAM_READ_TIMEOUT_SECONDS", "30")),
        gt=0,
    )
    lm_studio_write_timeout_seconds: float = Field(
        default_factory=lambda: float(os.getenv("LM_STUDIO_WRITE_TIMEOUT_SECONDS", "10")),
        gt=0,
    )
    lm_studio_pool_timeout_seconds: float = Field(
        default_factory=lambda: float(os.getenv("LM_STUDIO_POOL_TIMEOUT_SECONDS", "5")),
        gt=0,
    )
    lm_studio_acquire_timeout_seconds: float = Field(
        default_factory=lambda: float(os.getenv("LM_STUDIO_ACQUIRE_TIMEOUT_SECONDS", "5")),
        gt=0,
    )
    lm_studio_max_tokens: int = Field(
        default_factory=lambda: int(os.getenv("LM_STUDIO_MAX_TOKENS", "768")),
        ge=1,
        le=1024,
    )
    lm_studio_temperature: float = Field(
        default_factory=lambda: float(os.getenv("LM_STUDIO_TEMPERATURE", "0.2")),
        ge=0,
        le=2,
    )
    lm_studio_seed: int = Field(default_factory=lambda: int(os.getenv("LM_STUDIO_SEED", "42")))
    lm_studio_max_prompt_tokens: int = Field(
        default_factory=lambda: int(os.getenv("LM_STUDIO_MAX_PROMPT_TOKENS", "3072")),
        ge=1,
        le=3072,
    )
    max_conversation_turns: int = Field(default_factory=lambda: int(os.getenv("MAX_CONVERSATION_TURNS", "6")))
    max_context_chars: int = Field(default_factory=lambda: int(os.getenv("MAX_CONTEXT_CHARS", "4500")))

    @field_validator("lm_studio_max_tokens", mode="before")
    @classmethod
    def clamp_lm_studio_max_tokens(cls, value: object) -> int:
        return min(1024, max(1, int(value)))

    @field_validator("vector_backend", mode="before")
    @classmethod
    def normalize_vector_backend(cls, value: object) -> str:
        normalized = str(value).strip().lower().split()[0] if str(value).strip() else "auto"
        return normalized if normalized in ("auto", "chromadb", "numpy") else "auto"

    cors_origins: List[str] = Field(
        default_factory=lambda: [
            o.strip()
            for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
            if o.strip()
        ]
    )

    def ensure_directories(self) -> None:
        for path in [self.storage_dir, self.upload_dir, self.vector_dir, self.bm25_dir, self.db_path.parent]:
            path.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_directories()
