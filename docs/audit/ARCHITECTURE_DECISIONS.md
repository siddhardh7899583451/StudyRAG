# Architecture Decisions

## Local inference

- LM Studio is accessed through the existing OpenAI-compatible HTTP API.
- Automatic transport retries remain zero.
- One process-local semaphore is used to prevent overlapping local inference.
- HTTPX read/write/connect/pool values are independently configurable.

## Document lifecycle

- SQLite owns document and committed chunk metadata.
- Files remain outside the indexing stores and are not deleted until index cleanup succeeds.
- Re-index and startup recovery restore/rebuild the last committed chunks.
- Cross-store operations are recoverable, but not represented as atomic transactions.

## Evidence

- Structural citation validity is recorded separately from claim support.
- Retrieval evidence and generated answer faithfulness are not conflated.
- Broad questions require an evidence-aware roadmap and may still abstain.
