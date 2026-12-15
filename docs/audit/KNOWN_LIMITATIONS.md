# Known Limitations

- Character-based estimation is conservative but not exact model tokenization.
- Asyncio semaphore and sliding-window limiting are process-local.
- Cross-store document operations are recoverable, not atomic.
- Structural citation validity does not prove claim support.
- Broad-query decomposition can improve retrieval coverage but cannot guarantee complete topic coverage.
- The 100-item baseline is retrieval-oriented and not a genuine generation benchmark.
- Real LM Studio integration remains a separate optional test.
- Windows CI and frontend automated tests remain incomplete.
