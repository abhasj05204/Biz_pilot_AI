# Database foundation

Initial migration creates business_ideas and analysis_runs only. Remaining entities and authentication are pending. Set BIZPILOT_DATABASE_URL to a PostgreSQL SQLAlchemy URL using the psycopg driver. From backend run `python -m alembic upgrade head`. Use a disposable test database for integration tests. Never run downgrade against valuable data without a backup. Docker database remains separate from the Windows PostgreSQL service.
