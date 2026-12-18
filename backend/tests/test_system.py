from fastapi.testclient import TestClient
from app.main import create_app
from app.config import Settings


def test_health():
    with TestClient(create_app()) as client:
        response = client.get('/health')
        assert response.status_code == 200
        assert response.json() == {'status': 'ok', 'service': 'bizpilot-api'}


def test_readiness_does_not_claim_unverified_dependencies():
    with TestClient(create_app()) as client:
        response = client.get('/ready')
        assert response.status_code == 503
        assert response.json()['status'] == 'dependencies_not_verified'


def test_openapi():
    with TestClient(create_app()) as client:
        assert '/health' in client.get('/openapi.json').json()['paths']


def test_environment_configuration(monkeypatch):
    monkeypatch.setenv('BIZPILOT_ENVIRONMENT', 'test')
    assert Settings().environment == 'test'
