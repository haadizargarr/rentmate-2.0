"""add tenant and tenancy tables

Revision ID: a89c31e92d47
Revises: f56e48718f87
Create Date: 2026-10-08 17:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a89c31e92d47'
down_revision: Union[str, Sequence[str], None] = 'f56e48718f87'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('tenants',
    sa.Column('owner_id', sa.Uuid(), nullable=False),
    sa.Column('first_name', sa.String(length=100), nullable=False),
    sa.Column('last_name', sa.String(length=100), nullable=False),
    sa.Column('email', sa.String(length=255), nullable=False),
    sa.Column('phone', sa.String(length=32), nullable=True),
    sa.Column('date_of_birth', sa.Date(), nullable=True),
    sa.Column('gender', sa.String(length=32), nullable=True),
    sa.Column('identification_number', sa.String(length=100), nullable=True),
    sa.Column('emergency_contact_name', sa.String(length=200), nullable=True),
    sa.Column('emergency_contact_phone', sa.String(length=32), nullable=True),
    sa.Column('emergency_contact_relationship', sa.String(length=100), nullable=True),
    sa.Column('status', sa.String(length=32), nullable=False),
    sa.Column('notes', sa.Text(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint('length(first_name) > 0', name='chk_tenant_first_name_not_empty'),
    sa.CheckConstraint('length(last_name) > 0', name='chk_tenant_last_name_not_empty'),
    sa.ForeignKeyConstraint(['owner_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_tenants_email'), 'tenants', ['email'], unique=False)
    op.create_index(op.f('ix_tenants_owner_id'), 'tenants', ['owner_id'], unique=False)

    op.create_table('tenancies',
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.Column('property_id', sa.Uuid(), nullable=False),
    sa.Column('building_id', sa.Uuid(), nullable=True),
    sa.Column('unit_id', sa.Uuid(), nullable=True),
    sa.Column('room_id', sa.Uuid(), nullable=True),
    sa.Column('bed_id', sa.Uuid(), nullable=True),
    sa.Column('start_date', sa.Date(), nullable=False),
    sa.Column('end_date', sa.Date(), nullable=True),
    sa.Column('status', sa.String(length=32), nullable=False),
    sa.Column('monthly_rent', sa.Numeric(precision=12, scale=2), nullable=False),
    sa.Column('security_deposit', sa.Numeric(precision=12, scale=2), nullable=False),
    sa.Column('notes', sa.Text(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint('monthly_rent >= 0', name='chk_tenancy_rent_non_negative'),
    sa.CheckConstraint('security_deposit >= 0', name='chk_tenancy_deposit_non_negative'),
    sa.CheckConstraint('end_date IS NULL OR end_date >= start_date', name='chk_tenancy_dates_valid'),
    sa.ForeignKeyConstraint(['bed_id'], ['beds.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['building_id'], ['buildings.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['property_id'], ['properties.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['room_id'], ['rooms.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['unit_id'], ['units.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_tenancies_bed_id'), 'tenancies', ['bed_id'], unique=False)
    op.create_index(op.f('ix_tenancies_building_id'), 'tenancies', ['building_id'], unique=False)
    op.create_index('ix_tenancies_occupancy_lookup', 'tenancies', ['property_id', 'room_id', 'bed_id', 'status'], unique=False)
    op.create_index(op.f('ix_tenancies_property_id'), 'tenancies', ['property_id'], unique=False)
    op.create_index(op.f('ix_tenancies_room_id'), 'tenancies', ['room_id'], unique=False)
    op.create_index(op.f('ix_tenancies_tenant_id'), 'tenancies', ['tenant_id'], unique=False)
    op.create_index(op.f('ix_tenancies_unit_id'), 'tenancies', ['unit_id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_tenancies_unit_id'), table_name='tenancies')
    op.drop_index(op.f('ix_tenancies_tenant_id'), table_name='tenancies')
    op.drop_index(op.f('ix_tenancies_room_id'), table_name='tenancies')
    op.drop_index(op.f('ix_tenancies_property_id'), table_name='tenancies')
    op.drop_index('ix_tenancies_occupancy_lookup', table_name='tenancies')
    op.drop_index(op.f('ix_tenancies_building_id'), table_name='tenancies')
    op.drop_index(op.f('ix_tenancies_bed_id'), table_name='tenancies')
    op.drop_table('tenancies')
    op.drop_index(op.f('ix_tenants_owner_id'), table_name='tenants')
    op.drop_index(op.f('ix_tenants_email'), table_name='tenants')
    op.drop_table('tenants')
