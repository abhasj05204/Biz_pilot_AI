"""Store immutable business plan snapshots."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
revision = '0002_saved_plans'
down_revision = '0001_initial'
branch_labels = None
depends_on = None

def upgrade():
    op.create_table('saved_plans',
        sa.Column('id',sa.Uuid(),primary_key=True),
        sa.Column('title',sa.String(200),nullable=False),
        sa.Column('geography',sa.String(200),nullable=False),
        sa.Column('currency',sa.String(3),nullable=False),
        sa.Column('schema_version',sa.String(20),nullable=False),
        sa.Column('snapshot',JSONB(),nullable=False),
        sa.Column('created_at',sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False))
    op.create_index('ix_saved_plans_created_at','saved_plans',['created_at'])

def downgrade():
    op.drop_index('ix_saved_plans_created_at',table_name='saved_plans')
    op.drop_table('saved_plans')
