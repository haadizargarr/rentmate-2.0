"""Add documents and document_history tables

Revision ID: f4g5h6i7j8k9
Revises: e3f4g5h6i7j8
Create Date: 2026-10-10 22:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'f4g5h6i7j8k9'
down_revision: str | None = 'e3f4g5h6i7j8'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Create documents table
    op.create_table(
        'documents',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('CURRENT_TIMESTAMP'),
            nullable=False,
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('CURRENT_TIMESTAMP'),
            nullable=False,
        ),
        sa.Column('owner_user_id', sa.UUID(), nullable=False),
        sa.Column('property_id', sa.UUID(), nullable=True),
        sa.Column('building_id', sa.UUID(), nullable=True),
        sa.Column('unit_id', sa.UUID(), nullable=True),
        sa.Column('room_id', sa.UUID(), nullable=True),
        sa.Column('bed_id', sa.UUID(), nullable=True),
        sa.Column('tenant_id', sa.UUID(), nullable=True),
        sa.Column('tenancy_id', sa.UUID(), nullable=True),
        sa.Column('household_id', sa.UUID(), nullable=True),
        sa.Column('maintenance_request_id', sa.UUID(), nullable=True),
        sa.Column('rent_charge_id', sa.UUID(), nullable=True),
        sa.Column('payment_id', sa.UUID(), nullable=True),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('category', sa.String(length=50), server_default='OTHER', nullable=False),
        sa.Column('original_filename', sa.String(length=255), nullable=False),
        sa.Column('storage_key', sa.String(length=255), nullable=False),
        sa.Column('mime_type', sa.String(length=100), nullable=False),
        sa.Column('file_extension', sa.String(length=20), nullable=False),
        sa.Column('file_size_bytes', sa.BigInteger(), nullable=False),
        sa.Column(
            'visibility',
            sa.String(length=32),
            server_default='AUTHORIZED_PARTIES',
            nullable=False,
        ),
        sa.Column(
            'verification_status',
            sa.String(length=32),
            server_default='PENDING',
            nullable=False,
        ),
        sa.Column('expiry_date', sa.Date(), nullable=True),
        sa.Column('uploaded_by_user_id', sa.UUID(), nullable=False),
        sa.Column('verified_by_user_id', sa.UUID(), nullable=True),
        sa.Column('verified_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('archived_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint('length(title) > 0', name='chk_document_title_not_empty'),
        sa.CheckConstraint(
            'length(storage_key) > 0',
            name='chk_document_storage_key_not_empty',
        ),
        sa.CheckConstraint(
            'length(original_filename) > 0',
            name='chk_document_original_filename_not_empty',
        ),
        sa.CheckConstraint('file_size_bytes > 0', name='chk_document_file_size_positive'),
        sa.ForeignKeyConstraint(['owner_user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['property_id'], ['properties.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['building_id'], ['buildings.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['unit_id'], ['units.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['room_id'], ['rooms.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['bed_id'], ['beds.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['tenancy_id'], ['tenancies.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['household_id'], ['households.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(
            ['maintenance_request_id'],
            ['maintenance_requests.id'],
            ondelete='SET NULL',
        ),
        sa.ForeignKeyConstraint(['rent_charge_id'], ['rent_charges.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['payment_id'], ['payments.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['uploaded_by_user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['verified_by_user_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('storage_key', name='uq_documents_storage_key'),
    )
    op.create_index('ix_documents_owner_user_id', 'documents', ['owner_user_id'])
    op.create_index('ix_documents_property_id', 'documents', ['property_id'])
    op.create_index('ix_documents_tenant_id', 'documents', ['tenant_id'])
    op.create_index('ix_documents_tenancy_id', 'documents', ['tenancy_id'])
    op.create_index('ix_documents_maintenance_request_id', 'documents', ['maintenance_request_id'])
    op.create_index('ix_documents_category', 'documents', ['category'])
    op.create_index('ix_documents_verification_status', 'documents', ['verification_status'])
    op.create_index('ix_documents_expiry_date', 'documents', ['expiry_date'])
    op.create_index('ix_documents_archived_at', 'documents', ['archived_at'])

    # 2. Create document_history table
    op.create_table(
        'document_history',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('CURRENT_TIMESTAMP'),
            nullable=False,
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('CURRENT_TIMESTAMP'),
            nullable=False,
        ),
        sa.Column('document_id', sa.UUID(), nullable=False),
        sa.Column('actor_user_id', sa.UUID(), nullable=False),
        sa.Column('action', sa.String(length=32), nullable=False),
        sa.Column('details', sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(['document_id'], ['documents.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['actor_user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        'ix_document_history_doc_created',
        'document_history',
        ['document_id', 'created_at'],
    )
    op.create_index('ix_document_history_actor_user_id', 'document_history', ['actor_user_id'])


def downgrade() -> None:
    op.drop_table('document_history')
    op.drop_table('documents')
