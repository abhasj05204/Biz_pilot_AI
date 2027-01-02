# Release stabilization checkpoint — 2 January 2027

Baseline: develop d0573b167cc049d43570e60751c7b662437ecb78. Source: owner's BizPilot_Manual_QA_Report.md, 30 unique browser queries (13 pass, 10 partial, 7 fail). Changes are software-only; no LLM retraining, no database deletion, no model promotion.

## Defect traceability

| Defect | Changes in this branch | Remaining verification |
|---|---|---|
| BP-01 | Order vocabulary, monthly expenses and natural runway extraction; scoped metrics | Browser Q1/Q20 |
| BP-02 | Numbered first-customer acquisition routing; avoid market-size fallback on ambiguous counts | Browser Q9 |
| BP-03 | Exact typed confirm/reject instruct dedicated review controls, never mutate | Browser Q3 |
| BP-04 | Qualitative comparison/methodology separated from historical fact requests; evidence guard retained | Browser Q14/Q18, unsupported current rates |
| BP-05 | Existing read-only market override integrated into demo launcher with preflight and container smoke | Owner must supply reviewed F04 snapshot; live exact lookup still pending |
| BP-06 | Bounded current-turn comparisons, food expansion gates, risk and demand methodology | Browser Q10/Q28/Q29 and novel sectors; not a general model accuracy claim |
| BP-07 | Current-turn advice language and calculator clarification/local response localization | Browser Q8/Q26; full UI and unrestricted translation are not included |
| BP-08 | Serviceable pct/market and capture pct aliases | Browser Q15/Q16 |
| BP-09 | Invalid revisions recorded as issues; confirm disabled for invalid/conflicting state | Browser Q30; API revalidates |
| BP-10 | Explicit CAC-only prompt extracts and validates spend/customer count, hands off prefilled form without automatically attaching results | Browser Q19 and standalone form; other required assumptions still must be entered |
| BP-11 | Existing memory-only session intentionally preserved, not replaced with insecure localStorage | Re-login test; persistent auth is a separately scoped security design |
| BP-12 | Optional OAuth, verification/recovery email and AI-provider configuration remain conditional | Do not advertise as available without working credentials and end-to-end tests |
| BP-13 | Explicit Saved Plans loading state; empty state only after successful history load | Browser slow-load and error state |

## Local validation

`PYTHONPATH=backend python -m unittest discover -s backend/tests -p test_release_stabilization.py -v`: 8 test methods passed including parameterized subtests; controlled retrieval response, synthetic SQLite fixture only. Python source compilation passed. This is not full CI, nor live browser verification. Historical data is a distinct deployment gate.

## Deployed historical evidence

Use existing reviewed F04_runtime_review.zip (owner's saved file; documented 73,611 WDI observations across 217 economies). Extract the reviewed market.sqlite3 privately and verify the accompanying receipt/checksum; do not put data or credentials into Git. If missing, follow docs/F04.md. From repo root with Docker Desktop running:

```powershell
python demo.py --market-snapshot "D:\path\to\market.sqlite3"
cloudflared tunnel --url http://localhost:5173
```

Do not run docker compose down -v: existing project records must be preserved. To run without a market snapshot, omit the option; verified facts will abstain. The launcher checks India population 2022 using the exact historical indicator before start and within the container. A source date, indicator, year, unit, hash and canonical URL are shown by the application. No market share, local addressable demand or live-rate estimates are substituted.

## Manual resume gate (new build required)

1. Obtain fresh tunnel URL; verify authenticated stack, sign in to the existing synthetic QA account. Keep real data untouched.
2. Rerun failed and partial baseline questions; run all 30 as regression on the new build, and 10 novel business questions. Record expected/actual, severity, screenshots and pass/partial/fail.
3. Check mobile 360/390/768 and desktop, keyboard focus/navigation, workspace dark/light controls, saved plan loading, account security, logout and revoked token; independent dummy account isolation.
4. Download and inspect both actual PDF binaries, including content, page count, currency, figures and layout. Optional AI/OAuth/email only if configured.
5. Never mark untested functionality as passing; release sign-off requires no P1, no unsafe assumption mutation, no invented facts, deterministic numerical matches and full CI.

Latest manual checkpoint is still the prior QA report: tunnel disconnected and no new build tested. No release approval or merge yet.
