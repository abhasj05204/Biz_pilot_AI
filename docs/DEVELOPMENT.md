# Development workflow

Create feature branches from develop, review changes in pull requests, test before promotion to main. Never commit .env files.

Optional local database: copy .env.example to .env, set a local password, then run `docker compose config --quiet` and `docker compose up -d db`. The container database is independent of the existing Windows PostgreSQL installation. Stop with `docker compose down` (retains data). Do not remove volumes unless intentional.

Backend dependencies are provisional ranges, not a tested lockfile. Frontend scaffold and CI are pending.
