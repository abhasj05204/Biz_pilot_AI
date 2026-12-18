# V1 system architecture

Status: proposed implementation design; not yet a running system.

## Components
- React/TypeScript browser client: idea intake, analysis status, comparison, report download.
- FastAPI application: validated API contracts, orchestration, persistence and authorization boundaries.
- Strategy engine: candidate generation, explicit weighted scoring, ranking and explanations.
- LLM adapter: provider-neutral structured generation; timeout, retry, schema validation and explicit failure states.
- RAG: licensed document ingestion, chunking, embeddings, retrieval and source provenance.
- ML: optional trained classifiers/recommenders only after dataset and baseline evaluation.
- Finance: deterministic Decimal-based monthly calculations, assumptions and scenarios; no LLM arithmetic as source of truth.
- PostgreSQL: ideas, runs, strategies, projections, provenance and report metadata.
- Report generator: render persisted analysis, not a second independent AI answer.

## Request lifecycle
1. Validate idea and assumptions; persist an analysis run.
2. Retrieve relevant evidence and classify industry when a validated model exists.
3. Generate and validate candidate strategies; score using explicit criteria.
4. Calculate financial scenarios for candidates with sufficient assumptions.
5. Produce audience, risk, monetization and go-to-market recommendations; distinguish evidence from assumptions.
6. Persist versioned outputs and expose comparison and report export.

## Boundaries
Provider keys remain server-side. Treat retrieved documents as untrusted data, not instructions. Do not invent citations or missing financial inputs. Use timeouts and bounded retries. Do not expose stack traces or credentials. Public deployment requires authentication, ownership checks and abuse controls before exposing private analyses. Local development may use a single-user mode bound to localhost.

## Decisions pending
LLM provider, embedding model, vector store, dataset suitability, hosting and authentication implementation. Use adapters to defer these choices without blocking backend foundation.
