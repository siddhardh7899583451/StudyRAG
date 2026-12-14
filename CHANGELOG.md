# Changelog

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
