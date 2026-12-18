from alembic import context
from app.db import Base, get_engine
from app import models  # register metadata
from app.config import get_settings

def run_migrations():
    if context.is_offline_mode():
        url = get_settings().database_url
        if not url:
            raise RuntimeError('Database URL not configured')
        context.configure(url=url, target_metadata=Base.metadata, literal_binds=True, dialect_opts={'paramstyle': 'named'})
        with context.begin_transaction():
            context.run_migrations()
    else:
        with get_engine().connect() as connection:
            context.configure(connection=connection, target_metadata=Base.metadata)
            with context.begin_transaction():
                context.run_migrations()

run_migrations()
