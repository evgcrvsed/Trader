"""Лоты для кабинета, а цены и инвентари — чтобы не загружать их заново после перезапуска"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0004'
down_revision = '0003'


def upgrade() -> None:
    op.create_table(
        'lots',
        sa.Column('listing_id', sa.String(20), primary_key=True),
        sa.Column('account_id', sa.Integer(), sa.ForeignKey('accounts.id', ondelete='CASCADE'), nullable=False),
        sa.Column('app_id', sa.String(10), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('title', sa.Text(), nullable=False),
        sa.Column('kind', sa.Text(), nullable=False),
        sa.Column('details', sa.Text(), nullable=False),
        sa.Column('icon', sa.Text(), nullable=False),
        sa.Column('price', sa.Integer(), nullable=False),
        sa.Column('seller_price', sa.Integer(), nullable=False),
        sa.Column('is_waiting', sa.Boolean(), nullable=False),
        sa.Column('listed_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_lots_account_id', 'lots', ['account_id'])
    op.create_table(
        'prices',
        sa.Column('app_id', sa.String(10), primary_key=True),
        sa.Column('name', sa.Text(), primary_key=True),
        sa.Column('buy_order', sa.Integer(), nullable=False),
        sa.Column('sell_order', sa.Integer(), nullable=False),
        sa.Column('currency', sa.Integer(), nullable=False),
        sa.Column('orders_count', sa.Integer(), nullable=False),
        sa.Column('sellers_count', sa.Integer(), nullable=False),
        sa.Column('checked_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        'inventories',
        sa.Column('account_id', sa.Integer(), sa.ForeignKey('accounts.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('app_id', sa.String(10), primary_key=True),
        sa.Column('items', JSONB(), nullable=False),
        sa.Column('loaded_at', sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('inventories')
    op.drop_table('prices')
    op.drop_table('lots')
