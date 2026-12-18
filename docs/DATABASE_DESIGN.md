# Database design (draft)

PostgreSQL relational schema; migrations will be implemented with Alembic. UUID identifiers, UTC timestamps, numeric monetary values and explicit currency codes.

| Entity | Core fields |
|---|---|
| users | id, email, created_at (authentication phase) |
| business_ideas | id, owner_id, title, description, industry_hint, geography, currency, created_at |
| analysis_runs | id, idea_id, status, schema_version, model_version, assumptions, error_code, created_at, completed_at |
| strategies | id, run_id, rank, model_type, rationale, score, score_breakdown, monetization, audience, risks, go_to_market |
| financial_scenarios | id, strategy_id, scenario_name, currency, assumptions, initial_investment |
| monthly_projections | id, scenario_id, month_index, revenue, variable_cost, fixed_cost, net_cash_flow, closing_cash |
| evidence_sources | id, source_uri, title, license, retrieved_at, content_hash |
| evidence_links | id, run_id, source_id, chunk_id, claim_reference |
| reports | id, run_id, format, storage_key, created_at |

## Constraints
Foreign keys for all relationships; unique (run_id, rank), (strategy_id, scenario_name), (scenario_id, month_index); month index 1–12; rank positive; currency consistent within each scenario. Monetary values use NUMERIC, never binary floating point. JSONB for evolving structured payloads with application-level validation. Index foreign keys and run status. Define deletion and retention policies before public deployment.

Vector storage is not selected. Store source metadata independently of the embedding implementation. No database migration or table creation has occurred yet.
