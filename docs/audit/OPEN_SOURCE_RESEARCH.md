# Open-Source Research

## Researched repositories

| Repository | License | Relevance |
|---|---|---|
| `infiniflow/ragflow` | Apache-2.0 | RAG indexing and ingestion patterns |
| `deepset-ai/haystack` | Apache-2.0 | Retrieval composition and multi-query retriever patterns |
| `WickTech/lumen-rag` | MIT | Evaluation evidence spans and answer validation |
| `sugeerth/production-rag` | MIT | Local FastAPI hybrid retrieval and incremental indexing |
| `DSwithadithya/rag-hybrid-search` | No license assertion found | Citation verification and confidence evaluation patterns |
| `ferrnandom/Hybrid-RAG` | No license assertion found | RRF and hybrid retrieval pattern |
| `lmstudio-ai/lmstudio-python` | MIT | OpenAI-compatible local model integration |
| `encode/httpx` | BSD-3-Clause | Timeout and HTTP transport behavior |
| `openai/openai-python` | Apache-2.0 | OpenAI-compatible client and retry semantics |
| `chroma-core/chroma` | Apache-2.0 | Upsert/delete collection behavior |
| `huggingface/sentence-transformers` | Apache-2.0 | Local embeddings |
| `vibrantlabsai/ragas` | Apache-2.0 | RAG metric categories |
| `open-telemetry/opentelemetry-python` | Apache-2.0 | Telemetry |
| `docling-project/docling` | MIT | Future extraction research |
| `pymupdf/PyMuPDF` | AGPL-3.0 | PDF research; not adopted due licensing/complexity |

## Adopted patterns

- SQLite as the recoverable document/chunk source of truth.
- RRF fusion and hybrid retrieval already present and retained.
- Conservative context removal and explicit output reservation.
- Structural validation separated from semantic claim-support judgment.
- No paid or mandatory external services.

## Deferred

- Replacing SQLite/vector/BM25 with managed infrastructure.
- Mandatory Ragas/OpenTelemetry dependencies.
- AGPL PDF tooling.
- Cross-process Redis coordination.
