"""Initial business idea and analysis run tables."""
from alembic import op
import sqlalchemy as sa

revision = '0001_initial'
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.create_table('business_ideas', sa.Column('id', sa.Uuid(), primary_key=True), sa.Column('title', sa.String(200), nullable=False), sa.Column('description', sa.Text(), nullable=False), sa.Column('geography', sa.String(200), nullable=False), sa.Column('currency', sa.String(3), nullable=False), sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_table('analysis_runs', sa.Column('id', sa.Uuid(), primary_key=True), sa.Column('idea_id', sa.Uuid(), sa.ForeignKey('business_ideas.id'), nullable=False), sa.Column('status', sa.String(16), nullable=False), sa.Column('schema_version', sa.String(20), nullable=False), sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False), sa.CheckConstraint("status IN ('queued','running','completed','failed')", name='ck_run_status'))
    op.create_index('ix_analysis_runs_idea_id', 'analysis_runs', ['idea_id'])

def downgrade():
    op.drop_index('ix_analysis_runs_idea_id', table_name='analysis_runs')
    op.drop_table('analysis_runs')
    op.drop_table('business_ideas')
