# Backend foundation

From `backend/`, create a virtual environment, install `requirements-dev.txt`, run `python -m pytest`, then `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`.

Endpoints: `/health` confirms process liveness; `/ready` intentionally returns 503 until database integration; `/docs` exposes OpenAPI documentation.

Optional container build from repository root: `docker build -t bizpilot-api ./backend` and `docker run --rm -p 127.0.0.1:8000:8000 bizpilot-api`.

No API key needed. Database connection, authentication and business analysis endpoints are not implemented yet. Do not expose this development service publicly.
