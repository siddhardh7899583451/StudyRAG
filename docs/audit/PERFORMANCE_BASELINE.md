# Performance Baseline

## Verified

- Full backend test suite: 71.19 seconds.
- Frontend build: 1.10 seconds in the latest observed run.
- Frontend production bundle: approximately 181.73 KB JavaScript and 0.43 KB HTML.

## Not measured

- Real LM Studio generation latency.
- Context-fit prompt tokenization.
- GPU/model warm-up time.
- Multi-worker concurrent inference.
- Retrieval latency with production-sized private document sets.

No performance improvement is claimed without live measurements.
