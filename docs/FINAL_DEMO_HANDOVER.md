# BizPilot AI — demo release and intelligence handover

## Quick start (Windows)

From the repository root, with Docker Desktop running and Python installed:
 
```powershell
git switch develop
git pull --ff-only origin develop
python demo.py
```

The launcher creates a missing private .env with matching generated database credentials, preserves an existing configuration, builds the containers, checks database readiness and the authenticated web proxy, and opens the local site. For an existing database volume retain the original password. Never commit .env or erase a volume to resolve a configuration problem. The default local site is http://localhost:5173 and API readiness is http://127.0.0.1:8000/ready.

If launching headless, run `python demo.py --no-browser`. If Python is unavailable use the manual setup in README.md. Diagnose with `docker compose ps` and `docker compose logs --tail 80 api db web`. Stop using `docker compose down` (do not append -v for a real user's database).

## Architecture and model

```mermaid
flowchart TD
    UI[React founder workspace] --> API[FastAPI authentication and typed API]
    API --> DB[(PostgreSQL projects and snapshots)]
    API --> ORCH[Intent routing and conversation state]
    ORCH --> FIN[Confirmed decimal calculators]
    ORCH --> STR[Local strategy and model ranking]
    ORCH --> RAG[Reviewed knowledge retrieval and optional historical evidence]
    RAG --> CHECK[Evidence and uncertainty gates]
    STR --> CHECK
    FIN --> CHECK
    CHECK --> RESP[Validated response and PDF reports]
    LLM[Optional opt-in configured provider] --> CHECK
```

The default local path is deterministic rules and project knowledge. The optional compatible hosted provider is configured privately, with user consent. Its guarded advisory path selects vetted options. The full Studio provider analysis has schema, evidence and fallback checks. Neither provider availability nor a successful real output should be inferred from environment defaults. The optional provider can be GPT-OSS-120B when entitled and configured. Raw V4 is preserved on owner Drive as an experiment; it is not deployed or permitted to invent calculations.

## Demo walkthrough (five minutes)

1. Visit landing page, switch the light/dark theme and select Get started. Register with a synthetic email address and a password of at least 12 characters. Sign in explicitly.
2. Open a new analysis, choose Meal subscription and edit its geography and assumptions. Describe the buyer and delivery model. Run analysis locally. Compare the five business models and choose one.
3. Enter price, units, variable costs, fixed costs and initial cash. Inspect the scenario and cash-flow tables. Verify assumptions before accepting. Save the plan, reopen it, preview and export a PDF.
4. In Project Advisor, create a project. Ask `Revenue; units 57; price INR 125`. Review and confirm to see INR 7,125.00. Try an unconfirmed price revision; it must not replace the previous confirmed result until confirmed. Another useful example is `TAM; potential buyers 3700; monthly spend INR 25` → INR 1,110,000.00 per year after confirmation.
5. Ask for the current market share of a local business. With no verified matching source it should abstain. Ask about pricing and inspect knowledge excerpts.
6. Go to My Projects and reopen the saved project. Log out. If time permits demonstrate bounded Hindi inputs such as `मासिक राजस्व; मासिक इकाइयाँ ४८; बिक्री मूल्य ₹२५०`, yielding INR 12,000.00 after confirmation.

## Viva notes

BizPilot is a business decision-support application. The frontend handles interactive workflows and visualization; FastAPI validates inputs and coordinates intent routing, exact arithmetic, business recommendations, retrieval, report composition and authenticated storage. A language model may interpret a user's goal or select a bounded recommendation. The calculator's output is authoritative for financial metrics. RAG selects related evidence and distinguishes source scope from live statistics. PostgreSQL preserves user, session, project version and immutable plan snapshots with object ownership checks. PDF reports are derived from saved validated plans.

The team experimented with Qwen 2.5 1.5B Instruct and QLoRA adapters V1–V4. V4 used 518 training, 71 validation and 59 eligible experimental test rows, 3 epochs, 99 updates, rank 16 and FP16/NF4 on Tesla T4. Validation loss improved across epochs. The final result had 3/15 strict objective successes, including 2/14 numeric and 1/1 tool, with 15/15 structured-valid objective outputs. Forty-four answers require subjective review. The aggregate claim signals are heuristics. Model accuracy for general business advice remains unknown. The team's production-relevant strategy is to use validated tools and evidence-backed orchestration.

Technical references: [architecture](ARCHITECTURE.md), [original master plan](FINAL_MASTER_PLAN.md), [progress](FINAL_PROGRESS.md), [financial engine](F05.md), [conversation engine](F07.md), [reports](F09.md), [authentication](F10_AUTHENTICATION.md). The live OpenAPI document is available at http://127.0.0.1:8000/docs and the Alembic migrations in backend define the canonical database schema. Do not claim public deployment or unrestricted language support.

## Evaluation and remaining gates

Use the frozen public BIB fixture suite and the focused fresh API cases in the final release tests. Historical Stage 3B public contracts were 799/800, 1 retrieval label miss. The final retrieval alias adds commonly relevant payment fees, refunds and discounts to pricing/contribution questions, without changing expected labels. The public suite is authored regression data, including known template-similarity and subjective constraints; it is not an independent estimate of chatbot accuracy.

Explicit supported Hindi aliases and numeral normalization improve selected finance and market input recognition. Unknown Hindi phrasing is retained; the local response may use Hinglish, and full Hindi-language fluency is unverified. The CPU-only Stage 4 diagnostic notebook is optional and can explain stricter raw-model errors using the existing owner-held run without further training. No protected evaluation gate was opened. Independent model and dataset acceptance remains outstanding.

OAuth, email and live external provider require real operator credentials, privacy/terms checks and live verification; the local demo uses password-based accounts and local intelligence. Additional proprietary or third-party data must pass use-rights review before public distribution. Production mode remains blocked by the existing release guard. Public hosting and commercial readiness are separate from the authenticated local demo.

## Backup, restore and rollback

For the local stack, make a database backup from a trusted machine. In PowerShell run these commands, using the configured POSTGRES_USER and POSTGRES_DB from your private .env (the defaults below are bizpilot and bizpilot_ai).

```powershell
docker compose exec db pg_dump -U bizpilot -d bizpilot_ai -Fc -f /tmp/bizpilot.dump
docker compose cp db:/tmp/bizpilot.dump ./bizpilot.dump
docker compose exec db rm /tmp/bizpilot.dump
```

Restore first into a separate disposable database with pg_restore --exit-on-error and compare saved projects, users and snapshots. Treat dumps as sensitive account/business data. Never overwrite a live DB during a restore drill. The CI restore commands are in .github/workflows/demo-release.yml.

Before updating, record the current git SHA, make a backup and stop writes. Rebuild from the known previous good commit in a separate checkout if rollback is needed. For schema changes, review migration compatibility and restore the corresponding backup to a separate verified database before switching the service. Do not force-reset developer branches or run docker compose down -v on persistent local data.

## Verification commands

From backend with a disposable migrated database and Python dependencies installed:
```bash
python -m pytest
python -m evaluation.bib1000.evaluate --output /tmp/bizpilot-public --mode integrated
```

From frontend: `npm ci`, `npm run build`, `npm run test:e2e`. The CI authenticated browser workflow also covers account and project isolation. The Local demo release workflow performs an actual Compose launcher, authenticated proxy smoke, disposable restore and restart validation.
