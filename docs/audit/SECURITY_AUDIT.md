# Security Audit

## Confirmed controls

- Untrusted document text is neutralized before prompt use.
- Upload filenames are sanitized and path traversal is blocked.
- SQLite and vector operations use local storage.
- No LM Studio subprocess startup or model loading is attempted.
- Transport retries are disabled.
- `.env` and private storage are excluded from the Git publication review.

## Remaining controls

- Upload memory and aggregate request limits require further review.
- Prompt citations should not be treated as claims of factual proof.
- Cross-process rate limiting and inference admission remain process-local.
