# StudyRAG — Free, Open-Source, Evidence-Backed RAG Learning Platform

StudyRAG is a free and open-source local-first Retrieval-Augmented Generation (RAG) learning and examination preparation platform. It is designed for consumer Windows hardware with **zero paid API keys**, using **FastAPI**, **React + TypeScript**, **Sentence Transformers (`all-MiniLM-L6-v2`)**, **ChromaDB**, **BM25**, **Reciprocal Rank Fusion (RRF)**, **SQLite**, and **LM Studio** with an **honest extractive fallback** when no LLM is running. The current implementation has audited reliability improvements, but live production-readiness claims should be validated with real LM Studio and private-document workloads.

## Key Capabilities
- **Document Management**: Upload PDF, DOCX, TXT, CSV, PPTX with magic-byte validation, SHA-256 deduplication, page-number preservation, background indexing with live status feedback, re-indexing, and full vector+DB cleanup on delete.
- **Modular RAG Pipeline**: Query rewriting, multi-query expansion, semantic vector search, BM25 keyword search, Reciprocal Rank Fusion (RRF), optional Cross-Encoder reranking, parent-child retrieval, context compression, strict prompt-injection isolation, and insufficient-evidence rejection.
- **Learning & Exam Prep**: Beginner Mode (4 levels + Mermaid diagrams), Topic Intelligence, evidence-backed MCQ Quiz Generator, Mock Examinations (MCQ + short + long answer), cited extractive fallbacks, SM-2-style Flashcard reviews with due/mastery tracking, and document summaries.
- **Document Comparison**: Compare shared concepts and document-specific keyword coverage with cited supporting passages. Coverage differences are evidence cues, not automatic claims that a topic or contradiction is absent.
- **Learning Analytics**: Track indexed documents, questions asked, quiz average and attempts, flashcards due/mastered, and recent activity from the dashboard.
- **Exports**: Download flashcards and quiz/mock exam results as CSV, import flashcards into Anki using tab-separated text, or save evidence-backed document summaries as Markdown.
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

# Install LM Studio from https://lmstudio.ai, download google/gemma-4-e4b
# in its Discover tab, then start the local server.

# Start the backend in one terminal.
cd backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# In a second terminal opened at the repository root, install and start the frontend.
cd frontend
npm ci
npm run dev
```

Python 3.11 or newer and Node.js/npm are required. On Windows, run `install.bat`
once from the repository root to create `.venv`, install dependencies, and create
`.env`; then run `start.bat` to launch the backend and frontend. The scripts do
not require manual virtual-environment activation. GitHub Actions uses Node.js
24 LTS and Python 3.11.

## Architecture

- **Frontend:** React, TypeScript, and Vite (`frontend/`).
- **API and persistence:** FastAPI and SQLite (`backend/` and `storage/db/`).
- **Retrieval:** sentence-transformer embeddings, vector search, BM25, reciprocal
  rank fusion, and optional cross-encoder reranking.
- **Generation:** local LM Studio when available, with an extractive fallback.
- **Evaluation:** dataset and metrics tools in `evaluation/` and `backend/app/evaluation/`.

## Using StudyRAG

Open the frontend URL printed by Vite (normally `http://127.0.0.1:5173`). The
backend API and interactive API documentation are available at
`http://127.0.0.1:8000` and `http://127.0.0.1:8000/docs`. Uploaded files,
indexes, and study data are stored locally under `storage/`.

To use local model generation, install LM Studio, download `google/gemma-4-e4b`
from its Discover tab, and start the LM Studio local server
(default URL `http://localhost:1234`). In StudyRAG **Settings**, choose the
server URL, select **Connect / refresh models**, pick a model currently loaded
in LM Studio, and save. Models are downloaded and loaded in LM Studio; StudyRAG
lists the models the server currently exposes. If LM Studio is disconnected,
evidence-backed extractive answers remain available. Local generation waits up
to 120 seconds by default before falling back; adjust
`LM_STUDIO_TIMEOUT_SECONDS` in `.env` if your hardware needs more time.

On first launch, use **Load sample documents** to explore the app or choose
your own files from the Dashboard or Documents panel. Indexing happens in the
background; wait for documents to show **indexed** before searching or
comparing them.

The Compare panel separates concepts supported across selected documents from
topics observed in only some selected documents and shows source/page evidence
for each. It uses extracted keywords and does not infer that a topic is
definitively absent or that differing passages are contradictions.

## Reviews and Exports

Flashcards are scheduled for review using a lightweight SM-2-style interval:
successful reviews gradually increase the interval, while a missed card returns
to a short review interval. Use **Review due** in the Flashcards panel to focus
on cards currently due. The panel also shows due and mastered counts.

The interface provides CSV downloads for flashcards, quiz history, and graded
mock exams, plus a Markdown download of each indexed document's cited key
points. **Export for Anki** downloads UTF-8 tab-separated text with Front, Back,
and Tags fields (one card per row, no header). These exports are generated
locally by the backend.

## Docker

Docker Compose starts the backend API only:

```powershell
docker compose up --build
```

Run the frontend separately with `cd frontend`, `npm ci`, and `npm run dev`.
LM Studio is an external service: run its local server on the host to enable
generation. Compose defaults to `http://host.docker.internal:1234/v1`; set
`LM_STUDIO_BASE_URL` in the shell or the repository's ignored `.env` file to
use another LM Studio server. If LM Studio is unavailable, evidence-backed
extractive answers remain available.

## Running Tests & Evaluation

```powershell
cd C:\Projects\StudyRAG\backend
python -m unittest discover -s tests -v
```

## 100-Item Retrieval Benchmark

This baseline was measured against all 100 entries in `evaluation/dataset.json`
using the checked-in sample documents, the CPU `all-MiniLM-L6-v2` embedder, the
NumPy vector backend, and the deterministic lexical reranker. The full report is
in [`evaluation/baseline_100_items.json`](evaluation/baseline_100_items.json).
Latency is machine-dependent. The reported faithfulness and relevancy scores are
retrieval-text proxies; this benchmark does not generate answers with an LLM.

| Strategy | Hit Rate@5 | MRR | nDCG@5 | Context Precision | Context Recall | Avg Retrieval Latency (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Vector | 1.0000 | 0.9283 | 0.9445 | 0.2580 | 1.0000 | 15.89 |
| BM25 | 1.0000 | 0.9650 | 0.9660 | 0.2973 | 1.0000 | 0.21 |
| Hybrid (RRF) | 1.0000 | 0.9450 | 0.9561 | 0.2580 | 1.0000 | 16.19 |
| Hybrid + lexical rerank | 1.0000 | 0.9650 | 0.9691 | 0.2600 | 1.0000 | 16.93 |

### Reproducing the benchmark

Start the backend, then run these PowerShell commands from the repository root
to index the sample documents and execute all 100 evaluation cases:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/documents/load-samples
$body = ConvertTo-Json @{ top_k = 5; max_items = 100 }
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/evaluation/run `
  -ContentType "application/json" -Body $body
```

The API writes the latest run to the ignored local file
`evaluation/reports/latest_comparison.json`.

## Data Backup
Back up `storage/db/studyrag.db`, `storage/uploads/`, `storage/vectors/`, and `storage/bm25/` to preserve your documents, study progress, and indexes.
