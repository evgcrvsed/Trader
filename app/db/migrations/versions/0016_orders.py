"""Заявки на покупку. Старая очередь sniper_items боту больше не нужна, но её строки остаются в базе"""

import sqlalchemy as sa
from alembic import op

revision = '0016'
down_revision = '0015'


def upgrade() -> None:
    op.create_table(
        'orders',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('account_id', sa.Integer(), sa.ForeignKey('accounts.id', ondelete='CASCADE'), nullable=False),
        sa.Column('app_id', sa.String(10), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('price', sa.Integer(), nullable=False),
        sa.Column('best_order', sa.Integer(), nullable=False),
        sa.Column('order_id', sa.String(30), nullable=True),
        sa.Column('placed_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('closed_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        'ix_orders_standing', 'orders', ['account_id', 'app_id', 'name'], unique=True, postgresql_where=sa.text('closed_at IS NULL'),
    )


def downgrade() -> None:
    op.drop_table('orders')
