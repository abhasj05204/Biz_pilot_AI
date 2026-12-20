from datetime import datetime
from uuid import UUID, uuid4
from sqlalchemy import String, Text, DateTime, ForeignKey, func, CheckConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base

class BusinessIdea(Base):
    __tablename__ = 'business_ideas'
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    geography: Mapped[str] = mapped_column(String(200))
    currency: Mapped[str] = mapped_column(String(3))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

class AnalysisRun(Base):
    __tablename__ = 'analysis_runs'
    __table_args__ = (CheckConstraint("status IN ('queued','running','completed','failed')", name='ck_run_status'),)
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    idea_id: Mapped[UUID] = mapped_column(ForeignKey('business_ideas.id'), index=True)
    status: Mapped[str] = mapped_column(String(16), default='queued')
    schema_version: Mapped[str] = mapped_column(String(20), default='1')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

class SavedPlan(Base):
    __tablename__ = 'saved_plans'
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    title: Mapped[str] = mapped_column(String(200))
    geography: Mapped[str] = mapped_column(String(200))
    currency: Mapped[str] = mapped_column(String(3))
    schema_version: Mapped[str] = mapped_column(String(20), default='1')
    snapshot: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
