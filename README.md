# StudyRAG — Free, Open-Source, Evidence-Backed RAG Learning Platform

StudyRAG is a production-grade, 100% free and open-source Retrieval-Augmented Generation (RAG) learning and examination preparation platform. It runs locally on consumer hardware (tested for Windows 11, 8 GB RAM, CPU-compatible) with **zero paid API keys**, using **FastAPI**, **React + TypeScript**, **Sentence Transformers (`all-MiniLM-L6-v2`)**, **ChromaDB**, **BM25**, **Reciprocal Rank Fusion (RRF)**, **SQLite**, and **Ollama (`qwen2.5:1.5b`)** with an **honest extractive fallback** when no LLM is running.

## Key Capabilities
- **Document Management**: Upload PDF, DOCX, TXT, CSV, PPTX with magic-byte validation, SHA-256 deduplication, page-number preservation, re-indexing, and full vector+DB cleanup on delete.
- **Modular RAG Pipeline**: Query rewriting, multi-query expansion, semantic vector search, BM25 keyword search, Reciprocal Rank Fusion (RRF), optional Cross-Encoder reranking, parent-child retrieval, context compression, strict prompt-injection isolation, and insufficient-evidence rejection.
- **Learning & Exam Prep**: Beginner Mode (4 levels + Mermaid diagrams), Topic Intelligence, Evidence-Backed MCQ Quiz Generator, Mock Examinations (MCQ + short + long answer), Flashcards with mastery tracking, Document Comparison, and Summarization.
- **Evaluation Framework**: 100-item verified dataset (`evaluation/dataset.json`) comparing `vector`, `bm25`, `hybrid`, and `hybrid_rerank` across Hit Rate, MRR, nDCG, Context Precision/Recall, Faithfulness, Relevancy, and Latency.

## Installation (Windows)

```powershell
# Clone the repository, then enter its directory.
cd StudyRAG

# Create and activate a Python virtual environment.
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install backend dependencies.
python -m pip install -r requirements.txt

# Create local configuration.
copy .env.example .env

# Optional: install Ollama separately, then download the local model.
ollama pull qwen2.5:1.5b

# Start the backend in one terminal.
cd backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# In a second terminal, install and start the frontend.
cd StudyRAG\frontend
npm install
npm run dev
```

Python 3.11 or newer and Node.js/npm are required. The Windows `install.bat` and
`start.bat` scripts are also available; run `install.bat` from the repository
after activating the virtual environment.

## Architecture

- **Frontend:** React, TypeScript, and Vite (`frontend/`).
- **API and persistence:** FastAPI and SQLite (`backend/` and `storage/db/`).
- **Retrieval:** sentence-transformer embeddings, vector search, BM25, reciprocal
  rank fusion, and optional cross-encoder reranking.
- **Generation:** local Ollama when available, with an extractive fallback.
- **Evaluation:** dataset and metrics tools in `evaluation/` and `backend/app/evaluation/`.

## Using StudyRAG

Open the frontend URL printed by Vite (normally `http://localhost:5173`). The
backend API and interactive API documentation are available at
`http://127.0.0.1:8000` and `http://127.0.0.1:8000/docs`. Uploaded files,
indexes, and study data are stored locally under `storage/`.

## Running Tests & Evaluation

```powershell
cd C:\Projects\StudyRAG\backend
python -m unittest discover -s tests -v
```

## Measured 100-Item Benchmark (Offline Fallback Mode)
| Strategy | Hit Rate@5 | MRR | nDCG@5 | Context Recall | Avg Latency (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Vector (NumPy fallback) | 0.84 | 0.6803 | 0.7553 | 0.8587 | 0.19 |
| BM25 | 1.00 | 0.9650 | 0.9660 | 1.0000 | 0.12 |
| Hybrid (RRF) | 0.96 | 0.8407 | 0.8881 | 0.9726 | 0.25 |
| Hybrid + Rerank | 0.99 | 0.9342 | 0.9503 | 0.9950 | 0.39 |

## Data Backup
Back up `storage/db/studyrag.db`, `storage/uploads/`, `storage/vectors/`, and `storage/bm25/` to preserve your documents, study progress, and indexes.
