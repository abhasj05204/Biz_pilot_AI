# F10 — Security and operational review

Development-only release boundary remains unchanged: the application explicitly prevents production mode before F11. Public access is **not** approved by this audit.

## Controls and findings

- Existing owner-scoped lookups (ideas, saved plans, conversation projects, report generation) enforce account isolation. PostgreSQL parameters/ORM queries handle user text; no raw user SQL interpolation was introduced. Existing account isolation and optimistic conversation lease tests are retained.
- RequestBoundary now rejects invalid/over-limit declared lengths before buffering, continues to count streamed data absent a length, strips conflicting managed response headers, and adds a restricted browser permissions policy and cross-domain-policy denial. Expanded test cases cover malformed lengths, oversize declared and streaming requests, and no-store.
- Sensitive API responses use no-store, frame denial, nosniff and no-referrer. No cross-origin API permission granted. Frontend auth token remains memory-only. Client text is React-escaped; no raw HTML injection introduced. Report source links retain HTTP(S) validation, escaped user strings and fixed download filenames.
- OAuth, email, password recovery and verification controls are recorded separately in F10_AUTHENTICATION.md. Only explicitly configured providers are enabled. Provider-specific live verification is required before launch.
- Guarded calculators and evidence retrieval are deterministic; unknown financial inputs and factual data abstain; prior raw Qwen candidates were not promoted. Prompt injection/material adversarial test results are in F10_AI_EVALUATION.md, not a claim of universal resistance.
- Dependency consistency checked using the installed Python environment. Offline npm audit output is not an authoritative current vulnerability scan; restricted network means a current complete advisory DB was not established. Pin/install/version/remote advisory scans are mandatory before external release.
- Existing IP-keyed rate limiters are process-local and single-instance only. Multi-replica deployment needs shared rate limiting and a trusted proxy configuration, including correct client-IP handling. Production load, bot/DDoS resistance and external pen-testing remain unverified.

## Release constraints

Do not expose the development-only no-auth workspace to the internet. No live Google, Apple or email credentials were supplied as part of this audit. Production TLS/domain, secret rotation, ingress security, monitor/backup/recovery and a current dependency scan belong to the F11 gate. Findings are not a certification or proof that the application has no vulnerabilities.
