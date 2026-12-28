# F01 repository audit and stabilization

Baseline: `develop` at `c5de5d173d015df002c72e2cb62b250ac01a24c1` (PRs #81 and #82 merged). This commit is the recovery reference. Foundation CI passed frontend build, backend dependency and migration tests, Compose configuration and runtime, ML smoke tests, and PDF ingestion on this baseline ([run](https://github.com/abhasj05204/Biz_pilot_AI/actions/runs/52310967531)).

| Area | Current repository baseline | Remaining work |
|---|---|---|
| Frontend | Vite Studio, account gate, analysis and assumptions, charts, saved plans, PDF export, guarded and manual calculator screens | F08 delivers a complete modern BizPilot site and SaaS experience, including public pages, onboarding, workspace, reports and responsive journeys. |
| Backend | FastAPI system, idea, analysis, guarded tools, calculator, scenario, strategy, plan and saved-plan routes | F02–F07 integrate intent routing, validated inputs, evidence, strategy and follow-ups. |
| Database | PostgreSQL via SQLAlchemy, with migrations 0001 initial, 0002 saved plans, and 0003 accounts and record owners | F01 checks account schema in account-mode readiness. F11 validates backup, restore, ownership and release configuration. |
| Data and RAG | Knowledge manifest, retrieval benchmarks, source registry and World Bank ingestion exist. Global engineering and audits are reproducible notebooks with private prerequisites. | F04 inventories private data availability and approved use, then verifies lookup coverage and citations in the application. |
| Model | Optional external provider, local rule-based fallback, and archived Qwen experiments | F03 evaluates strategies and clarification separately. The synthetic V3 report recorded 30/60 exact tool calls versus 59/60 for base. The direct calculator passed 60/60 supplied-input cases. Adapter promotion awaits evaluation. |
| Delivery | Docker Compose for loopback use, PDF export and automated suites | F09 checks report parity, F10 verifies full journeys, F11 reviews release blockers and F12 packages the handover. |

## Stabilization findings

- Account-mode readiness previously checked only the older tables. A database missing migration 0003 could appear ready while login or ownership queries would fail. F01 checks the account and session tables and the two record-owner columns. Regression coverage covers an older schema, a partial schema and the expected schema.
- The browser test suite uses disposable single-user mode. Account and ownership coverage is in the backend suite. Run the account-mode browser walkthrough in F10 before release.
- The explicit production startup guard remains active. Public release depends on authentication and ownership verification, TLS, abuse controls, secret rotation, account recovery, retention and restore testing. See [Studio verification](STUDIO.md).
- Live provider behavior and private Drive dataset availability remain later-phase verification items. The CI suites verify the checked-in data and code.

## Verification

Use Foundation CI and all workflows triggered by the F01 PR before merging. The browser workflow exercises the application against a migrated disposable database. Record final check links and merge status in the phase handoff.
