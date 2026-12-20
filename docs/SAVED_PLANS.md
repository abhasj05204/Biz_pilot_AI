# Saved business plans

Apply the new migration from backend/ with the existing virtual environment and configured PostgreSQL URL: python -m alembic upgrade head. Back up existing data before schema changes. Migration 0002 adds saved_plans without modifying existing ideas or runs.

POST /api/v1/saved-plans accepts the same input as POST /api/v1/plans. It validates and recomputes the financial projection and strategy ranking, then stores a versioned JSONB snapshot. It does not invoke the LLM again.

GET /api/v1/saved-plans?limit=20&offset=0 lists metadata, newest first. GET /api/v1/saved-plans/{id} retrieves the stored plan. GET /api/v1/saved-plans/{id}/pdf renders the saved snapshot. DELETE /api/v1/saved-plans/{id} permanently removes it. No update endpoint: create a new snapshot for a revision.

The workspace Saved plans tab lists saved records, displays a summary and links to PDF download. Creating saved plans currently requires the API; cross-panel creation UI remains pending.

Local single-user only. No authentication or ownership checks. Do not expose these endpoints publicly. Snapshots contain user input and retrieved excerpts; only store material permitted for local retention. AI provenance is client-supplied and not authenticated. Reports are generated on demand, not stored as binary files. Separate normalized analysis-run persistence remains pending.
