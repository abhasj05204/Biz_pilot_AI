"""Additive authentication, recovery and durable mail infrastructure."""
from alembic import op
import sqlalchemy as sa

revision = '0005_account_security'
down_revision = '0004_conversations'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('user_accounts', sa.Column('email_verified_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('user_accounts', sa.Column('display_name', sa.String(160), nullable=True))
    op.create_table('oauth_identities',
        sa.Column('provider', sa.String(16), primary_key=True),
        sa.Column('subject', sa.String(255), primary_key=True),
        sa.Column('user_id', sa.Uuid(), sa.ForeignKey('user_accounts.id', ondelete='CASCADE'), nullable=False),
        sa.Column('provider_email', sa.String(254)),
        sa.UniqueConstraint('provider', 'user_id', name='uq_oauth_identity_provider_user'))
    op.create_index('ix_oauth_identities_user_id', 'oauth_identities', ['user_id'])
    op.create_table('oauth_attempts',
        sa.Column('state_hash', sa.String(64), primary_key=True),
        sa.Column('provider', sa.String(16), nullable=False),
        sa.Column('browser_hash', sa.String(64), nullable=False),
        sa.Column('nonce', sa.String(128), nullable=False),
        sa.Column('pkce_verifier', sa.String(128)),
        sa.Column('link_session_hash', sa.String(64)),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False))
    op.create_table('oauth_handoffs',
        sa.Column('token_hash', sa.String(64), primary_key=True),
        sa.Column('user_id', sa.Uuid(), sa.ForeignKey('user_accounts.id', ondelete='CASCADE'), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False))
    op.create_table('account_actions',
        sa.Column('token_hash', sa.String(64), primary_key=True),
        sa.Column('user_id', sa.Uuid(), sa.ForeignKey('user_accounts.id', ondelete='CASCADE'), nullable=False),
        sa.Column('purpose', sa.String(16), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('user_id', 'purpose', name='uq_account_action_purpose'))
    op.create_index('ix_account_actions_user_id','account_actions',['user_id'])
    op.create_table('email_outbox',
        sa.Column('idempotency_key', sa.String(128), primary_key=True),
        sa.Column('recipient', sa.String(254), nullable=False),
        sa.Column('kind', sa.String(24), nullable=False),
        sa.Column('encrypted_payload', sa.Text()),
        sa.Column('status', sa.String(16), nullable=False),
        sa.Column('attempts', sa.Integer(), nullable=False),
        sa.Column('next_attempt_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('sent_at', sa.DateTime(timezone=True)),
        sa.Column('last_error', sa.String(48)))
    op.create_index('ix_email_outbox_next_attempt_at','email_outbox',['next_attempt_at'])


def downgrade():
    # Only removes the F10 account metadata and delivery queues; original users/sessions remain.
    for table in ('email_outbox','account_actions','oauth_handoffs','oauth_attempts','oauth_identities'):
        op.drop_table(table)
    op.drop_column('user_accounts','display_name')
    op.drop_column('user_accounts','email_verified_at')
