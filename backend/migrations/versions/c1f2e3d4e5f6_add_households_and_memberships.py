"""Add households and household_memberships tables

Revision ID: c1f2e3d4e5f6
Revises: b91d45e82f10
Create Date: 2026-10-08 22:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'c1f2e3d4e5f6'
down_revision: Union[str, None] = 'b91d45e82f10'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create households table
    op.create_table(
        'households',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('owner_id', sa.UUID(), nullable=False),
        sa.Column('property_id', sa.UUID(), nullable=False),
        sa.Column('building_id', sa.UUID(), nullable=True),
        sa.Column('unit_id', sa.UUID(), nullable=True),
        sa.Column('room_id', sa.UUID(), nullable=True),
        sa.Column('name', sa.String(length=150), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('status', sa.String(length=32), server_default='ACTIVE', nullable=False),
        sa.CheckConstraint('length(name) > 0', name='chk_household_name_not_empty'),
        sa.ForeignKeyConstraint(['owner_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['property_id'], ['properties.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['building_id'], ['buildings.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['unit_id'], ['units.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['room_id'], ['rooms.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_households_owner_id', 'households', ['owner_id'], unique=False)
    op.create_index('ix_households_property_id', 'households', ['property_id'], unique=False)
    op.create_index('ix_households_building_id', 'households', ['building_id'], unique=False)
    op.create_index('ix_households_unit_id', 'households', ['unit_id'], unique=False)
    op.create_index('ix_households_room_id', 'households', ['room_id'], unique=False)
    op.create_index('ix_households_status', 'households', ['status'], unique=False)

    # 2. Create household_memberships table
    op.create_table(
        'household_memberships',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('household_id', sa.UUID(), nullable=False),
        sa.Column('tenant_id', sa.UUID(), nullable=False),
        sa.Column('tenancy_id', sa.UUID(), nullable=True),
        sa.Column('role', sa.String(length=32), server_default='MEMBER', nullable=False),
        sa.Column('status', sa.String(length=32), server_default='ACTIVE', nullable=False),
        sa.Column('joined_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('left_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(['household_id'], ['households.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['tenancy_id'], ['tenancies.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_household_memberships_household_id', 'household_memberships', ['household_id'], unique=False)
    op.create_index('ix_household_memberships_tenant_id', 'household_memberships', ['tenant_id'], unique=False)
    op.create_index('ix_household_memberships_tenancy_id', 'household_memberships', ['tenancy_id'], unique=False)
    op.create_index('ix_household_memberships_status', 'household_memberships', ['status'], unique=False)


def downgrade() -> None:
    op.drop_table('household_memberships')
    op.drop_table('households')
