# API security boundaries

API POST/PUT/PATCH request bodies are capped at 2 MiB before parsing, including streamed bodies. API responses use no-store and HTTP responses add nosniff, frame denial and no-referrer. These are defense-in-depth controls, not authentication. The local workspace remains single-user. Public deployment requires authenticated sessions, per-user record ownership, CSRF protection where applicable, TLS, upstream request timeouts and rate limits, secret management and security testing. Do not expose the current API publicly.
