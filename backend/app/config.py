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


@lru_cache
def get_settings() -> Settings:
    return Settings()
