import os
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.db import get_engine
from app.models import BusinessIdea, AnalysisRun

@pytest.mark.skipif(not os.getenv('BIZPILOT_DATABASE_URL'), reason='Requires migrated PostgreSQL test database')
def test_persist_idea_and_run():
    with Session(get_engine()) as session:
        idea = BusinessIdea(title='Test bakery', description='A local bakery', geography='India', currency='INR')
        session.add(idea)
        session.flush()
        run = AnalysisRun(idea_id=idea.id)
        session.add(run)
        session.flush()
        assert session.scalar(select(AnalysisRun).where(AnalysisRun.id == run.id)).status == 'queued'
        session.rollback()
