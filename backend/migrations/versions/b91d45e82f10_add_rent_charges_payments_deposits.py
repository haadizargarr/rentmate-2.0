"""Add rent_charges, payments, and deposit_transactions tables

Revision ID: b91d45e82f10
Revises: a89c31e92d47
Create Date: 2026-10-08 17:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'b91d45e82f10'
down_revision: Union[str, None] = 'a89c31e92d47'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create rent_charges table
    op.create_table(
        'rent_charges',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('tenancy_id', sa.UUID(), nullable=False),
        sa.Column('tenant_id', sa.UUID(), nullable=False),
        sa.Column('property_id', sa.UUID(), nullable=False),
        sa.Column('billing_period_start', sa.Date(), nullable=False),
        sa.Column('billing_period_end', sa.Date(), nullable=False),
        sa.Column('due_date', sa.Date(), nullable=False),
        sa.Column('amount', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('paid_amount', sa.Numeric(precision=12, scale=2), server_default='0.00', nullable=False),
        sa.Column('status', sa.String(length=32), server_default='PENDING', nullable=False),
        sa.Column('description', sa.String(length=255), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.CheckConstraint('amount >= 0', name='chk_rent_charge_amount_non_negative'),
        sa.CheckConstraint('paid_amount >= 0', name='chk_rent_charge_paid_amount_non_negative'),
        sa.CheckConstraint('billing_period_end >= billing_period_start', name='chk_rent_charge_billing_period_valid'),
        sa.ForeignKeyConstraint(['tenancy_id'], ['tenancies.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['property_id'], ['properties.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('tenancy_id', 'billing_period_start', 'billing_period_end', name='uq_rent_charge_tenancy_billing_period')
    )
    op.create_index('ix_rent_charges_tenancy_id', 'rent_charges', ['tenancy_id'], unique=False)
    op.create_index('ix_rent_charges_tenant_id', 'rent_charges', ['tenant_id'], unique=False)
    op.create_index('ix_rent_charges_property_id', 'rent_charges', ['property_id'], unique=False)
    op.create_index('ix_rent_charges_due_date', 'rent_charges', ['due_date'], unique=False)
    op.create_index('ix_rent_charges_status', 'rent_charges', ['status'], unique=False)
    op.create_index('ix_rent_charges_due_status', 'rent_charges', ['due_date', 'status'], unique=False)

    # 2. Create payments table
    op.create_table(
        'payments',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('rent_charge_id', sa.UUID(), nullable=True),
        sa.Column('tenancy_id', sa.UUID(), nullable=False),
        sa.Column('tenant_id', sa.UUID(), nullable=False),
        sa.Column('amount', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('payment_date', sa.Date(), nullable=False),
        sa.Column('payment_method', sa.String(length=32), server_default='CASH', nullable=False),
        sa.Column('reference_number', sa.String(length=100), nullable=True),
        sa.Column('receipt_number', sa.String(length=100), nullable=False),
        sa.Column('status', sa.String(length=32), server_default='COMPLETED', nullable=False),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.CheckConstraint('amount > 0', name='chk_payment_amount_positive'),
        sa.ForeignKeyConstraint(['rent_charge_id'], ['rent_charges.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['tenancy_id'], ['tenancies.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('receipt_number', name='uq_payment_receipt_number')
    )
    op.create_index('ix_payments_rent_charge_id', 'payments', ['rent_charge_id'], unique=False)
    op.create_index('ix_payments_tenancy_id', 'payments', ['tenancy_id'], unique=False)
    op.create_index('ix_payments_tenant_id', 'payments', ['tenant_id'], unique=False)
    op.create_index('ix_payments_payment_date', 'payments', ['payment_date'], unique=False)
    op.create_index('ix_payments_reference_number', 'payments', ['reference_number'], unique=False)
    op.create_index('ix_payments_receipt_number', 'payments', ['receipt_number'], unique=True)
    op.create_index('ix_payments_status', 'payments', ['status'], unique=False)

    # 3. Create deposit_transactions table
    op.create_table(
        'deposit_transactions',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('tenancy_id', sa.UUID(), nullable=False),
        sa.Column('tenant_id', sa.UUID(), nullable=False),
        sa.Column('transaction_type', sa.String(length=32), nullable=False),
        sa.Column('amount', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('transaction_date', sa.Date(), nullable=False),
        sa.Column('payment_method', sa.String(length=32), nullable=True),
        sa.Column('reference_number', sa.String(length=100), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.CheckConstraint('amount > 0', name='chk_deposit_tx_amount_positive'),
        sa.ForeignKeyConstraint(['tenancy_id'], ['tenancies.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_deposit_transactions_tenancy_id', 'deposit_transactions', ['tenancy_id'], unique=False)
    op.create_index('ix_deposit_transactions_tenant_id', 'deposit_transactions', ['tenant_id'], unique=False)
    op.create_index('ix_deposit_transactions_transaction_type', 'deposit_transactions', ['transaction_type'], unique=False)
    op.create_index('ix_deposit_transactions_transaction_date', 'deposit_transactions', ['transaction_date'], unique=False)


def downgrade() -> None:
    op.drop_table('deposit_transactions')
    op.drop_table('payments')
    op.drop_table('rent_charges')
