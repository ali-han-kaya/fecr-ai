"""v0.1.0-alpha - Initial schema with full decision set (D1-D11)

Revision ID: 0001_initial
Revises:
Create Date: 2026-08-30

Includes:
- 6 PostgreSQL ENUM types (need_status, check_type, check_status, decision_type, action_type, source_type)
- 9 tables (source_snapshots, organizations, needs, verification_checks, human_reviews, audit_logs, impact_events, reviewers, idempotency_keys)
- partnership metadata (D3) on organizations
- snapshot fetch_status tracking (D2 hibrit)
- Reviewer allow-list (D1)
- Idempotency cache (D8)
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
import uuid

revision = '0001_initial'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # Extensions
    op.execute('CREATE EXTENSION IF NOT EXISTS "pgcrypto";')
    op.execute('CREATE EXTENSION IF NOT EXISTS vector;')

    # ===== ENUM types (D6) =====
    need_status = postgresql.ENUM(
        'SUBMITTED', 'IN_REVIEW', 'VERIFIED', 'REJECTED', 'EXPIRED', 'ARCHIVED',
        name='need_status'
    )
    need_status.create(op.get_bind())

    check_type = postgresql.ENUM(
        'organization', 'source', 'need', 'amount', 'freshness',
        name='check_type'
    )
    check_type.create(op.get_bind())

    check_status = postgresql.ENUM(
        'pending', 'passed', 'failed',
        name='check_status'
    )
    check_status.create(op.get_bind())

    decision_type = postgresql.ENUM(
        'approved', 'rejected', 'modified',
        name='decision_type'
    )
    decision_type.create(op.get_bind())

    action_type = postgresql.ENUM(
        'external_link_click', 'donation_confirmed', 'fulfillment_confirmed',
        name='action_type'
    )
    action_type.create(op.get_bind())

    source_type = postgresql.ENUM(
        'organization_provided', 'admin_provided', 'system_generated',
        name='source_type'
    )
    source_type.create(op.get_bind())

    # ===== TABLES =====

    # source_snapshots — provenance for both orgs and needs (D2)
    op.create_table('source_snapshots',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('url', sa.Text(), nullable=False),
        sa.Column('captured_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column('content_hash', sa.Text(), nullable=False),
        sa.Column('raw_content', sa.Text(), nullable=True),
        sa.Column('fetch_status', sa.Text(), nullable=False, server_default='manual'),
        sa.Column('fetched_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('fetch_error', sa.Text(), nullable=True),
    )

    # organizations — D3 partner metadata
    op.create_table('organizations',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('is_partner', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('source_url', sa.Text(), nullable=False),
        sa.Column('source_snapshot_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('source_snapshots.id'), nullable=True),
        sa.Column('partnership_doc_url', sa.Text(), nullable=True),
        sa.Column('partner_since', sa.Date(), nullable=True),
        sa.Column('partner_added_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    # needs — D6 status enum
    op.create_table('needs',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id'), nullable=False),
        sa.Column('title', sa.Text(), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=True),
        sa.Column('unit', sa.Text(), nullable=True),
        sa.Column('cost_estimate', sa.Numeric(12,2), nullable=True),
        sa.Column('currency', sa.Text(), nullable=True),
        sa.Column('source_type', source_type, nullable=False, server_default='organization_provided'),
        sa.Column('source_url', sa.Text(), nullable=False),
        sa.Column('source_snapshot_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('source_snapshots.id'), nullable=True),
        sa.Column('requester_ref', sa.Text(), nullable=False),
        sa.Column('is_demo', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('status', need_status, nullable=False, server_default='SUBMITTED'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    # verification_checks — D6 check_type + check_status enums
    op.create_table('verification_checks',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('need_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('needs.id'), nullable=False),
        sa.Column('check_type', check_type, nullable=False),
        sa.Column('status', check_status, nullable=False, server_default='pending'),
        sa.Column('details', postgresql.JSONB(), nullable=True),
        sa.Column('performed_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('performed_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # human_reviews — D6 decision enum
    op.create_table('human_reviews',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('need_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('needs.id'), nullable=False),
        sa.Column('reviewer_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('decision', decision_type, nullable=False),
        sa.Column('comment', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # audit_logs — text status (audit is open-ended)
    op.create_table('audit_logs',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('entity_type', sa.Text(), nullable=False),
        sa.Column('entity_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('action', sa.Text(), nullable=False),
        sa.Column('actor_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('timestamp', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column('metadata', postgresql.JSONB(), nullable=True),
    )

    # impact_events — D6 action_type enum
    op.create_table('impact_events',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('need_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('needs.id'), nullable=False),
        sa.Column('action_type', action_type, nullable=False),
        sa.Column('occurred_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column('source_verification_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('human_reviews.id'), nullable=False),
        sa.Column('metadata', postgresql.JSONB(), nullable=True),
    )

    # reviewers — D1 reviewer allow-list
    op.create_table('reviewers',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('email', sa.Text(), nullable=False, unique=True),
        sa.Column('display_name', sa.Text(), nullable=False),
        sa.Column('active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_reviewers_email', 'reviewers', ['email'], unique=True)

    # idempotency_keys — D8
    op.create_table('idempotency_keys',
        sa.Column('key', sa.Text(), primary_key=True),
        sa.Column('endpoint', sa.Text(), nullable=False),
        sa.Column('response_json', postgresql.JSONB(), nullable=False),
        sa.Column('status_code', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_idempotency_keys_expires_at', 'idempotency_keys', ['expires_at'])

    # ===== INDEXES for query patterns =====
    op.create_index('ix_needs_status', 'needs', ['status'])
    op.create_index('ix_needs_is_demo', 'needs', ['is_demo'])
    op.create_index('ix_needs_organization_id', 'needs', ['organization_id'])
    op.create_index('ix_needs_created_at', 'needs', ['created_at'])
    op.create_index('ix_verification_checks_need_id', 'verification_checks', ['need_id'])
    op.create_index('ix_human_reviews_need_id', 'human_reviews', ['need_id'])
    op.create_index('ix_audit_logs_entity', 'audit_logs', ['entity_type', 'entity_id'])
    op.create_index('ix_audit_logs_timestamp', 'audit_logs', ['timestamp'])
    op.create_index('ix_impact_events_need_id', 'impact_events', ['need_id'])


def downgrade():
    op.drop_index('ix_impact_events_need_id', 'impact_events')
    op.drop_index('ix_audit_logs_timestamp', 'audit_logs')
    op.drop_index('ix_audit_logs_entity', 'audit_logs')
    op.drop_index('ix_human_reviews_need_id', 'human_reviews')
    op.drop_index('ix_verification_checks_need_id', 'verification_checks')
    op.drop_index('ix_needs_created_at', 'needs')
    op.drop_index('ix_needs_organization_id', 'needs')
    op.drop_index('ix_needs_is_demo', 'needs')
    op.drop_index('ix_needs_status', 'needs')
    op.drop_index('ix_idempotency_keys_expires_at', 'idempotency_keys')
    op.drop_index('ix_reviewers_email', 'reviewers')
    op.drop_table('idempotency_keys')
    op.drop_table('reviewers')
    op.drop_table('impact_events')
    op.drop_table('audit_logs')
    op.drop_table('human_reviews')
    op.drop_table('verification_checks')
    op.drop_table('needs')
    op.drop_table('organizations')
    op.drop_table('source_snapshots')
    op.execute('DROP TYPE IF EXISTS source_type')
    op.execute('DROP TYPE IF EXISTS action_type')
    op.execute('DROP TYPE IF EXISTS decision_type')
    op.execute('DROP TYPE IF EXISTS check_status')
    op.execute('DROP TYPE IF EXISTS check_type')
    op.execute('DROP TYPE IF EXISTS need_status')
