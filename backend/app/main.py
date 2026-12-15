"""FastAPI application entrypoint with CORS, structured logging, and graceful lifecycle."""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from app.api.container import AppContainer, create_container
from app.api.routes import build_router
from app.core.config import Settings, settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def create_app(cfg: Optional[Settings] = None) -> FastAPI:
    app_cfg = cfg or settings
    container = create_container(app_cfg)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        logger.info("StudyRAG backend starting up")
        container.documents.recover_incomplete_operations()
        yield
        logger.info("StudyRAG backend shutting down gracefully")

    app = FastAPI(
        title="StudyRAG API",
        description="Free, Open-Source, Evidence-Backed RAG Learning & Exam Preparation Platform",
        version="1.2.3",
        lifespan=lifespan,
    )

    @app.get("/", include_in_schema=False)
    def open_studyrag() -> RedirectResponse:
        return RedirectResponse(url="http://127.0.0.1:5173", status_code=302)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=app_cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.container = container
    app.include_router(build_router(container))
    return app


app = create_app()
