from fastapi.testclient import TestClient
from app.main import create_app
from app.config import Settings, get_settings


def test_health():
    with TestClient(create_app()) as client:
        response = client.get('/health')
        assert response.status_code == 200
        assert response.json() == {'status': 'ok', 'service': 'bizpilot-api'}


def test_readiness_does_not_claim_unverified_dependencies(monkeypatch):
    with monkeypatch.context() as m:
        m.delenv('BIZPILOT_DATABASE_URL', raising=False)
        get_settings.cache_clear()
        try:
            with TestClient(create_app()) as client:
                response = client.get('/ready')
                assert response.status_code == 503
                assert response.json()['status'] == 'dependencies_not_verified'
        finally:
            get_settings.cache_clear()


def test_openapi():
    with TestClient(create_app()) as client:
        assert '/health' in client.get('/openapi.json').json()['paths']


def test_environment_configuration(monkeypatch):
    monkeypatch.setenv('BIZPILOT_ENVIRONMENT', 'test')
    assert Settings().environment == 'test'


def test_readiness_waits_for_account_schema(monkeypatch):
    from sqlalchemy import create_engine, text
    from sqlalchemy.pool import StaticPool

    engine = create_engine(
        'sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool
    )
    monkeypatch.setattr('app.main.get_engine', lambda: engine)
    monkeypatch.setattr(
        'app.main.get_settings',
        lambda: Settings(auth_required=True, database_url='sqlite://'),
    )
    try:
        with engine.begin() as connection:
            for table in ('business_ideas', 'analysis_runs', 'saved_plans'):
                connection.execute(text(f'CREATE TABLE {table} (id INTEGER PRIMARY KEY)'))

        with TestClient(create_app()) as client:
            assert client.get('/health').status_code == 200
            assert client.get('/ready').status_code == 503

            with engine.begin() as connection:
                connection.execute(text('CREATE TABLE user_accounts (id INTEGER PRIMARY KEY)'))
                connection.execute(text('CREATE TABLE login_sessions (token_hash TEXT PRIMARY KEY)'))
                connection.execute(text('ALTER TABLE business_ideas ADD COLUMN owner_id INTEGER'))

            assert client.get('/ready').status_code == 503

            with engine.begin() as connection:
                connection.execute(text('ALTER TABLE saved_plans ADD COLUMN owner_id INTEGER'))

            # F07 must not claim readiness until the project memory migration exists.
            assert client.get('/ready').status_code == 503
            with engine.begin() as connection:
                connection.execute(text('CREATE TABLE conversation_projects (id INTEGER PRIMARY KEY, owner_id INTEGER, title TEXT, version INTEGER)'))
            assert client.get('/ready').status_code == 503
            with engine.begin() as connection:
                connection.execute(text('ALTER TABLE conversation_projects ADD COLUMN state TEXT'))
            # F10 introduces additional account-security tables and email verification.
            assert client.get('/ready').status_code == 503
            with engine.begin() as connection:
                connection.execute(text('ALTER TABLE user_accounts ADD COLUMN email_verified_at TEXT'))
                connection.execute(text('ALTER TABLE user_accounts ADD COLUMN display_name TEXT'))
                for table in ('oauth_identities','oauth_attempts','oauth_handoffs','account_actions'):
                    connection.execute(text(f'CREATE TABLE {table} (id INTEGER PRIMARY KEY)'))
            assert client.get('/ready').status_code == 503
            with engine.begin() as connection:
                connection.execute(text('CREATE TABLE email_outbox (id INTEGER PRIMARY KEY)'))
            assert client.get('/ready').status_code == 200
    finally:
        engine.dispose()

