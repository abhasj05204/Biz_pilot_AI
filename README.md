# BizPilot AI

A founder describes a business, adjusts assumptions, compares five revenue models and tests a launch plan against a year of cash flows. The studio runs locally with an optional external model. This branch is for development and evaluation.

## Run locally with Docker Desktop

**Quick demo:** With Docker Desktop running, use `python demo.py` from the repository root. See the [final demo and viva handover](docs/FINAL_DEMO_HANDOVER.md) for verification, limitations and rollback. Keep your existing .env and database credentials.

From a fresh checkout in PowerShell, create a local configuration if needed.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

Set a unique local password in POSTGRES_PASSWORD and the matching database URL. Use a URL-safe value. Keep the file private. With Docker running, start the stack.

```powershell
docker compose up --build -d
docker compose logs -f api
```

Open [the public site](http://127.0.0.1:5173) and choose Get started, or [open the workspace directly](http://127.0.0.1:5173/workspace) after [readiness](http://127.0.0.1:8000/ready) returns ok. Compose enables accounts. Register with a password of at least 12 characters. Registration returns you to sign-in without creating a session; enter your password and explicitly sign in to open the workspace. Sessions stay in memory, so sign in again after refreshing. Stop with `docker compose down` to retain the database volume. Keep ports bound to loopback.

## First walkthrough

1. In the workspace, open New analysis. Select Meal subscription. Edit the description and geography.
2. Open Assumptions. Confirm the delivery method, business buyer, inventory and recurring demand flags. Enter a plan name, goals, operating constraints and your own price, costs and starting cash. The initial figures are examples.
3. Choose Analyze idea. Look at Models and the trade-offs before selecting a different model. A unit must reflect the model, such as a paid account-month or commission received per booking. Edit the inputs if the unit changes.
4. Review audience, pricing tests, launch gates and risks. In Financials, compare starting demand and inspect negative balances. With the unmodified sample the three closing balances are INR 14,600, 29,000 and 43,400.
5. Save the plan, reopen it from Saved plans, or export the full English PDF. Editing a brief clears its current report. Earlier saved snapshots remain available until deleted.

## Intelligence and privacy

Local mode uses explicit rules and retrieves related project notes. It cannot measure real demand. For provider interpretation, configure BIZPILOT_LLM_API_KEY privately and check the provider option under Assumptions. Compose defaults to the Groq compatible endpoint and openai/gpt-oss-120b. Verify your entitlement and privacy terms first. The provider receives the brief, tool outputs and retrieved excerpts. The separate Manual tools AI analysis calls the configured provider directly. Local fallback is labeled. No user ideas are used for training.

## Development

See the [final master plan](docs/FINAL_MASTER_PLAN.md) and [phase progress](docs/FINAL_PROGRESS.md).

See [verification and release gaps](docs/STUDIO.md), [architecture](docs/ARCHITECTURE.md) and [API schema](http://127.0.0.1:8000/docs). Historical setup docs describe earlier milestones. For host development, use Python 3.13, Node 22 and a disposable PostgreSQL database. Set BIZPILOT_DATABASE_URL to a host-accessible postgresql+psycopg URL, not the container hostname. Run in separate terminals.

```powershell
cd backend
python -m pip install -r requirements-dev.txt
python -m alembic upgrade head
python -m pytest
$env:BIZPILOT_AUTH_REQUIRED="true"
python -m uvicorn app.main:app
```

```powershell
cd frontend
npm ci
npm run build
npm run dev
```

The standard Playwright suite requires a disposable local API with auth disabled, Vite stopped and Chromium installed via `npx playwright install chromium`. Run `npm run test:e2e` in frontend. Never expose single-user mode on a shared server. Source license and commercial use remain undecided.

## Optional historical market evidence (F04 preview)

Ask BizPilot supports exact annual national WDI indicators when a reviewed
snapshot is configured. Without one, factual requests safely abstain.
For the authenticated Docker demo with an owner-reviewed WDI SQLite file, run
`python demo.py --market-snapshot "C:\path\to\market.sqlite3"`. The launcher verifies
India population 2022 both before mounting and from the API container. Do not
commit the private snapshot. Repeat this flag on subsequent demo launches.
See [F04 evidence setup and evaluation](docs/F04.md) for the CPU-only Drive
notebook, source scope, configuration and test results. Market data is not
a current city-level market forecast.

## Project advisor (F07)

Open **Project advisor** in Studio, or **Persistent advisor** in Manual tools / Ask BizPilot. Create a named business project with a currency, context and (optionally) explicit strategy inputs. Ask a question, confirm proposed financial or sizing assumptions, then revise individual values with “update price to …” or “price … kar do”. The server retains confirmed and pending values separately and does not calculate from a pending revision. Cash is optional for operating profit, but required for runway.

Use Advanced project inputs for confirmed projections, subscription economics, scenarios, sensitivity and advanced market sizing; attach them to the project. Complete advanced finance and the strategy profile before saving an immutable plan snapshot. Reopen the project after sign-in, open saved snapshots and export their PDFs. Deleting a project deletes its conversation, not independently saved plan snapshots.

Apply Alembic migration `0004_conversations` (included in `alembic upgrade head`) before running the API. Account mode is required on shared environments; auth-disabled mode is an explicitly single-user local workspace. See [F07 architecture and verification](docs/F07.md).

## Premium website (F08)

The public homepage and workspace use Glacier & Cobalt liquid-glass styling, a real interactive desktop WebGL hero with accessible fallback, persistent light/dark/system themes and three context-specific branded loaders. See [design blueprint](docs/F08_DESIGN_BLUEPRINT.md) and [verification ledger](docs/F08.md). Use the workspace menu to open project advisor, finance, market data, strategy, scenarios, saved plans and reports. No new backend service is needed.


## Professional business reports (F09)

Save a confirmed plan in **Project advisor** or the existing plan tool. Open **Reports**, select a saved snapshot, choose one of seven report types, configure sections/charts/monthly tables, and preview before downloading. Reports use the original saved calculation results, currency, assumptions and evidence, with no extra AI calls. Existing snapshots and the legacy PDF export remain supported. The report ID lets the UI verify that the export corresponds to the preview. See [F09 report architecture, API options, sample generation and limitations](docs/F09.md).

## F10 product refinement and account security

The Glacier/Cobalt design now extends liquid-glass depth, dimensional icons and consistent controls across the workspace. See [F10](docs/F10.md) for the acceptance ledger and actual synthetic benchmark results. Registration still requires explicit sign-in. Password visibility, optional verification/recovery email and Google/Apple sign-in are implemented; third-party controls are disabled unless configured. Apply migration 0005 automatically using `docker compose up --build -d`; retain your existing PostgreSQL volume and credentials. Follow [account setup](docs/F10_AUTHENTICATION.md) to configure OAuth origin, provider secrets and encrypted SMTP outbox privately. No live third-party service is claimed verified without credentials. Production deployment remains blocked; do not start public service in development mode.

