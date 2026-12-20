import pytest
from app.config import get_settings
from app.main import create_app


def test_production_requires_security_release(monkeypatch):
    monkeypatch.setenv('BIZPILOT_ENVIRONMENT', 'production')
    get_settings.cache_clear()
    try:
        with pytest.raises(RuntimeError, match='Production release blocked'):
            create_app()
    finally:
        get_settings.cache_clear()
