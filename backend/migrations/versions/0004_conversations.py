from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = '0004_conversations'
down_revision = '0003_accounts'
branch_labels = None
depends_on = None

def upgrade():
    op.create_table('conversation_projects',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('owner_id', sa.Uuid(), sa.ForeignKey('user_accounts.id', ondelete='CASCADE'), nullable=True),
        sa.Column('title', sa.String(200), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('state', JSONB(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index('ix_conversation_projects_owner_id', 'conversation_projects', ['owner_id'])

def downgrade():
    op.drop_table('conversation_projects')
