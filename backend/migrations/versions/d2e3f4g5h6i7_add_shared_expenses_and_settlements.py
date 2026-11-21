"""Add shared_expenses, expense_participants, and settlements tables

Revision ID: d2e3f4g5h6i7
Revises: c1f2e3d4e5f6
Create Date: 2026-10-08 22:35:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'd2e3f4g5h6i7'
down_revision: Union[str, None] = 'c1f2e3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create shared_expenses table
    op.create_table(
        'shared_expenses',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('household_id', sa.UUID(), nullable=False),
        sa.Column('payer_tenant_id', sa.UUID(), nullable=False),
        sa.Column('title', sa.String(length=150), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('category', sa.String(length=50), server_default='OTHER', nullable=False),
        sa.Column('total_amount', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('expense_date', sa.Date(), nullable=False),
        sa.Column('status', sa.String(length=32), server_default='ACTIVE', nullable=False),
        sa.Column('created_by_user_id', sa.UUID(), nullable=False),
        sa.CheckConstraint('total_amount > 0', name='chk_shared_expense_amount_positive'),
        sa.CheckConstraint('length(title) > 0', name='chk_shared_expense_title_not_empty'),
        sa.ForeignKeyConstraint(['household_id'], ['households.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['payer_tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['created_by_user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_shared_expenses_household_id', 'shared_expenses', ['household_id'], unique=False)
    op.create_index('ix_shared_expenses_payer_tenant_id', 'shared_expenses', ['payer_tenant_id'], unique=False)
    op.create_index('ix_shared_expenses_category', 'shared_expenses', ['category'], unique=False)
    op.create_index('ix_shared_expenses_expense_date', 'shared_expenses', ['expense_date'], unique=False)
    op.create_index('ix_shared_expenses_status', 'shared_expenses', ['status'], unique=False)

    # 2. Create expense_participants table
    op.create_table(
        'expense_participants',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('expense_id', sa.UUID(), nullable=False),
        sa.Column('tenant_id', sa.UUID(), nullable=False),
        sa.Column('split_type', sa.String(length=32), nullable=False),
        sa.Column('share_amount', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('share_percentage', sa.Numeric(precision=5, scale=2), nullable=True),
        sa.CheckConstraint('share_amount >= 0', name='chk_participant_share_amount_non_negative'),
        sa.CheckConstraint('share_percentage IS NULL OR (share_percentage >= 0 AND share_percentage <= 100)', name='chk_participant_share_percentage_valid'),
        sa.ForeignKeyConstraint(['expense_id'], ['shared_expenses.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('expense_id', 'tenant_id', name='uq_expense_participant_tenant')
    )
    op.create_index('ix_expense_participants_expense_id', 'expense_participants', ['expense_id'], unique=False)
    op.create_index('ix_expense_participants_tenant_id', 'expense_participants', ['tenant_id'], unique=False)

    # 3. Create settlements table
    op.create_table(
        'settlements',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('household_id', sa.UUID(), nullable=False),
        sa.Column('from_tenant_id', sa.UUID(), nullable=False),
        sa.Column('to_tenant_id', sa.UUID(), nullable=False),
        sa.Column('amount', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('status', sa.String(length=32), server_default='PENDING', nullable=False),
        sa.Column('settlement_date', sa.Date(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_by_user_id', sa.UUID(), nullable=False),
        sa.CheckConstraint('amount > 0', name='chk_settlement_amount_positive'),
        sa.CheckConstraint('from_tenant_id != to_tenant_id', name='chk_settlement_distinct_tenants'),
        sa.ForeignKeyConstraint(['household_id'], ['households.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['from_tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['to_tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['created_by_user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_settlements_household_id', 'settlements', ['household_id'], unique=False)
    op.create_index('ix_settlements_from_tenant_id', 'settlements', ['from_tenant_id'], unique=False)
    op.create_index('ix_settlements_to_tenant_id', 'settlements', ['to_tenant_id'], unique=False)
    op.create_index('ix_settlements_status', 'settlements', ['status'], unique=False)


def downgrade() -> None:
    op.drop_table('settlements')
    op.drop_table('expense_participants')
    op.drop_table('shared_expenses')
