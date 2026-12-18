from functools import lru_cache
from typing import Literal
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix='BIZPILOT_', extra='ignore')
    environment: Literal['development', 'test', 'production'] = 'development'
    log_level: Literal['DEBUG', 'INFO', 'WARNING', 'ERROR'] = 'INFO'
    database_url: str | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
