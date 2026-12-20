# Local strategy workspace

Run the backend from backend/ using the existing virtual environment:
`python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`.

In a separate terminal from frontend/, run `npm install` then `npm run dev`. Open the localhost URL printed by Vite. The development and preview proxies forward /api to port 8000. No provider credentials belong in the frontend.

## Manual smoke checks

- Business models: select digital and recurring need; expect five ranked candidates with reasons.
- Finance: default illustrative inputs should produce 12 months for each of three scenarios. Check base revenue 120000 and closing cash 29000. Switch scenario detail.
- AI analysis: configure backend provider and RAG manifest using existing instructions. Submit a business idea and geography. Expect summary, assumptions, risks, audience, monetization, launch steps and retrieved evidence. Missing credentials or corpus must show an error, not fabricated results.
- Stop backend and submit again: an error should appear. Restart and retry.
- Switch tabs: inputs and results should remain in memory until page reload.

## Boundaries

Local-only development, no authentication, saved runs, PDF export, production deployment, or browser-level automated tests yet. Financial results are simplified calculations. Strategy scores are heuristics. AI outputs require validation. The frontend does not call a trained ML classifier.
