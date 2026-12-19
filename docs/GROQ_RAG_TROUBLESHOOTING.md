# Groq + BizPilot RAG local setup (Windows)

## Getting started

From the cloned development repo's backend folder, in PowerShell:

```powershell
cd "D:\My projects\BizPilot\BizPilot-Dev\backend"
Copy-Item .env.example .env
notepad .env
```

Edit only your local `backend/.env` and replace `replace_with_your_private_key` with the full Groq API key. Do not paste the secret into screenshots or commit it. The global `.gitignore` ignores `.env` and `backend/.dockerignore` excludes it from images. Ensure your Groq account remains on the free tier.

Then run:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/docs and run POST `/api/v1/intelligence/grounded` with:

```json
{"idea":"I want to start a subscription-based healthy tiffin delivery business for college students in India.","geography":"India","constraints":"Low startup budget"}
```

## Failure categories

- `200`: the AI returned a schema-valid answer, with retrieved evidence and citation IDs; this does *not* establish every claim is factually grounded.
- `422`: invalid user input.
- `429`: provider rate limited; avoid repeated rapid requests.
- `502`: model output invalid or provider rejected our strict JSON schema. Check for an up-to-date branch and safe HTTP-status logs. Never share raw provider responses or API keys.
- `503` credentials rejected: rotate or replace your key locally.
- `503` corpus unavailable: verify `BIZPILOT_RAG_MANIFEST` points to `../rag/knowledge/manifest.json`.
- `503` AI provider temporarily unavailable: check network and Groq's service status.

User screenshot showed a `503 Grounded analysis unavailable` from the earlier implementation. That error hides the underlying cause; it is not evidence the JSON input is wrong. The strict-output fix resolves an important possible cause and makes future failures distinguishable, but live endpoint success is not yet verified.

## Current scope

The RAG endpoint currently uses a small project-authored educational text corpus and *lexical* retrieval. Persistent dense-vector prototype and embedding adapter exist separately but are not wired to this HTTP endpoint. Do not claim production-grade semantic RAG, verified external citations, or factual accuracy based on this test.
