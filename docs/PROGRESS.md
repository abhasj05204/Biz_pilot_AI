# Development progress

- Phase 1: local environment verified by user, including PostgreSQL, WSL 2, Docker and Compose.
- Phase 2: repository initialization, modular scaffold, environment template and database Compose configuration.
- Pending: runtime verification, CI setup, architecture design, backend, database schema, AI/ML/RAG, frontend, testing and deployment.

## Decisions
Public repository; no license selected yet. Main is stable, develop is integration, feature branches use pull requests. No secrets or private academic data in Git.

Docker database uses PostgreSQL 17 and host port 5433 to avoid the existing local PostgreSQL service. This is a separate database, not a migration of local data. Version choice is provisional until database design.

## Current milestone (PR 5)
Backend foundation and architecture merged. Database migration, idea create/read APIs, deterministic finance projection, heuristic strategy ranking and API/database Compose integration implemented on feature branch; CI verification pending. No authentication, LLM, RAG, trained ML or full UI yet. Local-only use. Frontend lockfile pending.
