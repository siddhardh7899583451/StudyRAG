# Initial Readiness Audit

## Baseline

- Starting commit: `23bee88`
- Branch used for upgrade: `feature/studyrag-production-upgrade`
- Existing eleven-file local LLM refactor work was preserved and extended.
- No destructive Git operation or data migration was performed.

## Verified P0/P1 findings

- P1 fixed: API cancellation could release the inference semaphore before the synchronous worker completed.
- P1 fixed: document re-indexing and deletion now retain recoverable state in SQLite and can restore committed chunks.
- P1 improved: prompt budgeting includes formatting overhead and lowest-ranked context removal.
- P1 improved: citation output now receives structural validation, with claim support explicitly marked unverified.
- P1 improved: broad overview prompts generate focused subqueries.

## Verified P2 findings

- HTTPX clients are still created per generation/health call; connection reuse remains a P2 improvement.
- Concurrency is process-local.
- Existing upload handling reads request files into memory.
- Frontend build passes; frontend automated tests remain limited.
- Real LM Studio generation was not used as mandatory CI validation.

## Verification

- Backend: `34 passed, 6 subtests passed`
- Frontend production build: passed
- `git diff --check`: passed
