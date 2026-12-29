from datetime import datetime
from uuid import UUID, uuid4
from sqlalchemy import String, Text, DateTime, ForeignKey, func, CheckConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base

class UserAccount(Base):
    __tablename__ = 'user_accounts'
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(256))

class LoginSession(Base):
    __tablename__ = 'login_sessions'
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey('user_accounts.id', ondelete='CASCADE'), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

class BusinessIdea(Base):
    __tablename__ = 'business_ideas'
    owner_id: Mapped[UUID | None] = mapped_column(ForeignKey('user_accounts.id'), index=True)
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
    owner_id: Mapped[UUID | None] = mapped_column(ForeignKey('user_accounts.id'), index=True)
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    title: Mapped[str] = mapped_column(String(200))
    geography: Mapped[str] = mapped_column(String(200))
    currency: Mapped[str] = mapped_column(String(3))
    schema_version: Mapped[str] = mapped_column(String(20), default='1')
    snapshot: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)

class ConversationProject(Base):
    """One persisted advisor thread per business project; optimistic revision."""
    __tablename__ = 'conversation_projects'
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID | None] = mapped_column(ForeignKey('user_accounts.id', ondelete='CASCADE'), index=True)
    title: Mapped[str] = mapped_column(String(200))
    version: Mapped[int]
    state: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
