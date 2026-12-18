from functools import lru_cache
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from .config import get_settings

class Base(DeclarativeBase):
    pass

@lru_cache
def get_engine():
    url = get_settings().database_url
    if not url:
        raise RuntimeError('Database URL not configured')
    return create_engine(url, pool_pre_ping=True, connect_args={'connect_timeout': 5})

def get_session():
    with sessionmaker(bind=get_engine())() as session:
        yield session
