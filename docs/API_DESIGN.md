# API contract (draft)

Base path `/api/v1`; JSON unless downloading a PDF. FastAPI OpenAPI schema will be authoritative once implemented.

| Method | Path | Purpose |
|---|---|---|
| GET | /health | Process liveness |
| GET | /ready | Dependency readiness |
| POST | /api/v1/ideas | Validate and create idea |
| GET | /api/v1/ideas/{id} | Retrieve authorized idea |
| POST | /api/v1/ideas/{id}/analyses | Create analysis run (202) |
| GET | /api/v1/analyses/{id} | Run status and available results |
| GET | /api/v1/analyses/{id}/strategies | Ranked strategy candidates |
| GET | /api/v1/strategies/{id}/financials | Monthly scenarios and assumptions |
| GET | /api/v1/analyses/{id}/comparison | Comparable strategy metrics |
| GET | /api/v1/analyses/{id}/report | PDF export of completed run |

Idea input: title, description, geography, currency, optional budget, industry and constraints. Validate bounds and lengths; missing values are not silently replaced with factual claims.

Run states: queued, running, completed, failed. Partial outputs must be explicitly identified. Initial execution may be synchronous behind an orchestration interface; do not return 202 unless work is actually scheduled. Durable execution design required before deployment.

Errors: stable machine-readable code and human-readable message; 422 validation, 404 missing resource, 409 incompatible state, 429 rate limit, 503 dependency unavailable. Never leak provider credentials. Ownership checks required for non-local usage.
