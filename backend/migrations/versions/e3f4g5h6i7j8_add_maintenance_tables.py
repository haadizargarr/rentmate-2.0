"""Add maintenance_requests and maintenance_notes tables

Revision ID: e3f4g5h6i7j8
Revises: d2e3f4g5h6i7
Create Date: 2026-10-08 23:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'e3f4g5h6i7j8'
down_revision: Union[str, None] = 'd2e3f4g5h6i7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create maintenance_requests table
    op.create_table(
        'maintenance_requests',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('property_id', sa.UUID(), nullable=False),
        sa.Column('building_id', sa.UUID(), nullable=True),
        sa.Column('unit_id', sa.UUID(), nullable=True),
        sa.Column('room_id', sa.UUID(), nullable=True),
        sa.Column('bed_id', sa.UUID(), nullable=True),
        sa.Column('tenant_id', sa.UUID(), nullable=True),
        sa.Column('tenancy_id', sa.UUID(), nullable=True),
        sa.Column('household_id', sa.UUID(), nullable=True),
        sa.Column('title', sa.String(length=150), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('category', sa.String(length=50), server_default='OTHER', nullable=False),
        sa.Column('priority', sa.String(length=32), server_default='MEDIUM', nullable=False),
        sa.Column('status', sa.String(length=32), server_default='OPEN', nullable=False),
        sa.Column('reported_by_user_id', sa.UUID(), nullable=False),
        sa.Column('assigned_to_user_id', sa.UUID(), nullable=True),
        sa.Column('estimated_cost', sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column('actual_cost', sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column('reported_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('acknowledged_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('closed_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint('length(title) > 0', name='chk_maintenance_title_not_empty'),
        sa.CheckConstraint('length(description) > 0', name='chk_maintenance_desc_not_empty'),
        sa.CheckConstraint('estimated_cost IS NULL OR estimated_cost >= 0', name='chk_maintenance_estimated_cost_non_negative'),
        sa.CheckConstraint('actual_cost IS NULL OR actual_cost >= 0', name='chk_maintenance_actual_cost_non_negative'),
        sa.ForeignKeyConstraint(['property_id'], ['properties.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['building_id'], ['buildings.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['unit_id'], ['units.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['room_id'], ['rooms.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['bed_id'], ['beds.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['tenancy_id'], ['tenancies.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['household_id'], ['households.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['reported_by_user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['assigned_to_user_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_maintenance_requests_property_id', 'maintenance_requests', ['property_id'], unique=False)
    op.create_index('ix_maintenance_requests_building_id', 'maintenance_requests', ['building_id'], unique=False)
    op.create_index('ix_maintenance_requests_unit_id', 'maintenance_requests', ['unit_id'], unique=False)
    op.create_index('ix_maintenance_requests_room_id', 'maintenance_requests', ['room_id'], unique=False)
    op.create_index('ix_maintenance_requests_bed_id', 'maintenance_requests', ['bed_id'], unique=False)
    op.create_index('ix_maintenance_requests_tenant_id', 'maintenance_requests', ['tenant_id'], unique=False)
    op.create_index('ix_maintenance_requests_tenancy_id', 'maintenance_requests', ['tenancy_id'], unique=False)
    op.create_index('ix_maintenance_requests_household_id', 'maintenance_requests', ['household_id'], unique=False)
    op.create_index('ix_maintenance_requests_status', 'maintenance_requests', ['status'], unique=False)
    op.create_index('ix_maintenance_requests_priority', 'maintenance_requests', ['priority'], unique=False)
    op.create_index('ix_maintenance_requests_category', 'maintenance_requests', ['category'], unique=False)
    op.create_index('ix_maintenance_requests_assigned_to', 'maintenance_requests', ['assigned_to_user_id'], unique=False)
    op.create_index('ix_maintenance_requests_reported_at', 'maintenance_requests', ['reported_at'], unique=False)

    # 2. Create maintenance_notes table
    op.create_table(
        'maintenance_notes',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('maintenance_request_id', sa.UUID(), nullable=False),
        sa.Column('author_user_id', sa.UUID(), nullable=False),
        sa.Column('note', sa.Text(), nullable=False),
        sa.Column('is_internal', sa.Boolean(), server_default='false', nullable=False),
        sa.CheckConstraint('length(note) > 0', name='chk_maintenance_note_not_empty'),
        sa.ForeignKeyConstraint(['maintenance_request_id'], ['maintenance_requests.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['author_user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_maintenance_notes_request_id', 'maintenance_notes', ['maintenance_request_id'], unique=False)
    op.create_index('ix_maintenance_notes_author_id', 'maintenance_notes', ['author_user_id'], unique=False)


def downgrade() -> None:
    op.drop_table('maintenance_notes')
    op.drop_table('maintenance_requests')
