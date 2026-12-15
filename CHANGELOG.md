# Changelog

## [1.2.3] - 2026-12-15
### Fixed
- Made cancelled local inference requests retain the single-flight slot until the synchronous worker finishes.
- Added recoverable re-indexing and document deletion state for SQLite, vector, BM25, and original file stores.
- Corrected prompt-budget edge handling and added structural citation validation.
- Stripped inline comments from `.env` values so a copied `.env.example` can no longer corrupt settings such as `VECTOR_BACKEND`, and normalized invalid vector backend names to `auto`.

### Improved
- Added broad-query subqueries, distinct timeout classes, 429 `Retry-After`, and configured-model readiness metadata.
- Added audit, architecture, test, security, performance, and limitation documentation.

## [1.2.2] - 2026-12-15
### Added
- LM Studio local generation, connection health and loaded-model discovery, with a Settings model selector.

### Improved
- Updated Windows setup, Docker configuration, and documentation for the LM Studio-compatible API.

## [1.2.1] - 2026-12-14
### Improved
- Upgraded GitHub Actions to Node.js 24-compatible action releases and pinned the frontend build to Node.js 24 LTS.
- Clarified Chat latency labels and made document processing feedback accessible to assistive technology.
- Added visible flashcard loading and export progress, prevented overlapping reviews, and clarified successful downloads.

## [1.2.0] - 2026-12-14
### Added
- Structured multi-document comparisons that present cited shared concepts, document-specific keyword coverage, and differing cited explanations.
- Dashboard analytics for indexed documents, questions, all-time quiz averages and attempts, flashcards due/mastered, and recent activity.
- Anki-importable, tab-separated flashcard export with Front, Back, and Tags fields; the existing CSV export remains available.
- A first-run Dashboard flow for loading sample documents or uploading study files, with document-library guidance.

### Improved
- Comparison results explain that keyword coverage is evidence-based and do not claim that unobserved topics are absent or automatically infer contradictions.
- Search and Chat empty states guide new users to the Documents panel when no indexed material is available.

## [1.1.0] - 2026-12-14
### Added
- Queued uploads, sample imports, and re-index requests for background processing, with live document status and processing errors.
- SM-2-style flashcard scheduling with ease factor, review interval, next review date, due filtering, and mastery counts.
- CSV exports for flashcards, quiz history, and graded mock exams, plus Markdown exports for document key points.

### Improved
- Replaced weak learning fallbacks with cited, extractive explanations and clearer term-focused quiz and flashcard prompts while preserving Ollama explanations when useful.
- Added chat retrieval strategy, generation mode, latency, confidence, model, and citation-count metadata.
- Added explicit empty and loading feedback across the main panels.
- Hardened Docker health checks, made the host Ollama URL configurable, and documented the external Ollama and separately run frontend requirements.

## [1.0.1] - 2026-12-14
### Fixed
- Aligned `DB_PATH` configuration and resolve relative storage paths from the repository root.
- Added Vite environment typings so the TypeScript frontend builds cleanly.
- Made the configured retrieval limit apply to chat and search requests that omit `top_k`.

### Improved
- Added focused frontend panels, clearer upload/indexing feedback, and editable runtime settings.
- Added an isolated, reproducible 100-item retrieval baseline and documented its limitations.
- Strengthened Git/Docker ignore rules and configured CI to install project requirements and run offline backend tests plus the frontend build.
- Restricted the Docker-published API port to localhost and added a health check.

## [1.0.0] - 2026-12-14
### Added
- Complete FastAPI backend with SQLite persistence, security validators, and modular RAG pipeline.
- Document extractors (PDF, DOCX, PPTX, CSV, TXT) and chunkers (recursive, semantic, parent-child).
- Hybrid retrieval (Vector + BM25 + RRF + Reranker + Context Compression) and Ollama + Honest Extractive Fallback.
- Learning modules: Beginner Mode, Topic Intelligence, Quiz Generator, Mock Exam, Flashcards, Document Comparison, Summarization, and Conversation History.
- 100-item verified evaluation dataset and real benchmark runner.
- Complete React + TypeScript + Vite frontend (`frontend/`).
- Docker, GitHub Actions CI, and static Hugging Face portfolio demo (`deployment/huggingface/`).
- Automated test suite (`backend/tests/`) passing 6/6 test suites in 0.49s.
