# Guarded tools in the workspace

The development application now exposes two opt-in structured endpoints and
a Guarded tools navigation item. They do not call the configured AI provider
or the experimental Qwen adapter. The original Studio report and Manual tools
remain unchanged, including their illustrative defaults.

- POST /api/v1/guarded/financials accepts an explicit project/scenarios intent,
  a boolean confirmation, and partial structured values. Money and growth
  are decimal strings, monthly units are integers. Blank/absent fields trigger
  clarification without returning a projection; zero must be entered explicitly.
  Unknown keys, unconfirmed values and model proposals are rejected.
  It calls the existing deterministic engine via the structured guard.
- POST /api/v1/guarded/evidence requires a user-selected scope. Specific fact
  requests return needs_verified_evidence without opening the corpus or calling
  the provider. General guidance uses the configured reviewed local index
  (lexical by default; dense/hybrid require a configured local model), attaches
  source metadata, and labels the result guidance only. The query is not
  automatically classified and no factual answer is generated.
- Both routes share the application's conditional account dependency and API
  no-store boundary. Retrieval is rate-limited. No user inputs are persisted by
  these routes. Browser forms invalidate stale results on edits and clear
  financial confirmation after changing any value.

Run the backend tests with the existing test suite and the Playwright workflow
against the development server. The browser test verifies missing inputs, a
known cash calculation, invalidation, specific-fact abstention and actual corpus
guidance. The new path is not production approval, automatic free-text intent
classification or evidence entailment. Existing usage of AI in the legacy
report has not been replaced or independently validated.
