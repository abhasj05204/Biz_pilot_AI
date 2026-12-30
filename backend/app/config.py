from functools import lru_cache
from typing import Literal
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix='BIZPILOT_', extra='ignore', env_file='.env', env_file_encoding='utf-8')
    environment: Literal['development', 'test', 'production'] = 'development'
    log_level: Literal['DEBUG', 'INFO', 'WARNING', 'ERROR'] = 'INFO'
    auth_required: bool = False
    database_url: str | None = None
    llm_base_url: str | None = None
    rag_retrieval_mode: Literal['lexical', 'dense', 'hybrid'] = 'lexical'
    rag_embedding_model_path: str | None = None
    rag_manifest: str | None = None
    market_snapshot_path: str | None = None
    rag_index_path: str | None = None
    llm_model: str | None = None
    llm_api_key: SecretStr | None = None
    # Browser-safe same-origin frontend origin, never inferred from request headers.
    auth_public_origin: str = 'http://localhost:5173'
    google_client_id: str | None = None
    google_client_secret: SecretStr | None = None
    apple_client_id: str | None = None
    apple_team_id: str | None = None
    apple_key_id: str | None = None
    apple_private_key: SecretStr | None = None
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_mode: Literal['starttls','ssl'] = 'starttls'
    smtp_user: str | None = None
    smtp_password: SecretStr | None = None
    smtp_from: str | None = None
    # Fernet key used only for encrypted outbox payloads.
    email_outbox_key: SecretStr | None = None
    email_worker_enabled: bool = True
    require_verified_email: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
