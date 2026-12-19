# Local verification checklist (Windows)

Keep existing Data collections and synopsis private. Do not reset or clean the existing directory. Prefer cloning into a separate sibling directory, then checkout develop after the setup PR is merged.

Copy .env.example to .env in the clone and replace the example password in both POSTGRES_PASSWORD and BIZPILOT_DATABASE_URL (URL encode special characters). Start Docker Desktop. Run docker compose up -d --build. Check http://localhost:8000/health and /ready, and http://localhost:8000/docs. Stop with docker compose down (without -v to retain data).

In frontend, use npm ci after the generated lockfile is committed, then npm run dev. The current frontend is a scaffold, not a complete dashboard. Do not expose the unauthenticated API publicly.
