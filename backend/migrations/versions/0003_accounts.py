from alembic import op
import sqlalchemy as sa
revision='0003_accounts'
down_revision='0002_saved_plans'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('user_accounts',sa.Column('id',sa.Uuid(),primary_key=True),sa.Column('email',sa.String(254),nullable=False,unique=True),sa.Column('password_hash',sa.String(256),nullable=False))
    op.create_table('login_sessions',sa.Column('token_hash',sa.String(64),primary_key=True),sa.Column('user_id',sa.Uuid(),sa.ForeignKey('user_accounts.id',ondelete='CASCADE'),nullable=False),sa.Column('expires_at',sa.DateTime(timezone=True),nullable=False))
    op.create_index('ix_login_sessions_user_id','login_sessions',['user_id'])
    for table in ('business_ideas','saved_plans'):
        op.add_column(table,sa.Column('owner_id',sa.Uuid(),nullable=True))
        op.create_foreign_key('fk_'+table+'_owner',table,'user_accounts',['owner_id'],['id'])
        op.create_index('ix_'+table+'_owner_id',table,['owner_id'])

def downgrade():
    for table in ('business_ideas','saved_plans'):
        op.drop_index('ix_'+table+'_owner_id',table_name=table)
        op.drop_constraint('fk_'+table+'_owner',table,type_='foreignkey')
        op.drop_column(table,'owner_id')
    op.drop_table('login_sessions')
    op.drop_table('user_accounts')
