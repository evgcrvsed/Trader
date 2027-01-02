"""Кнопка старта и временный игнор"""

import sqlalchemy as sa
from alembic import op

revision = '0002'
down_revision = '0001'


def upgrade() -> None:
    op.add_column('accounts', sa.Column('direct_fallback', sa.Boolean(), server_default=sa.text('false'), nullable=False))
    op.add_column('accounts', sa.Column('is_trading', sa.Boolean(), server_default=sa.text('false'), nullable=False))
    op.add_column('ignored_items', sa.Column('price', sa.Integer(), nullable=True))
    op.add_column('ignored_items', sa.Column('until', sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column('ignored_items', 'until')
    op.drop_column('ignored_items', 'price')
    op.drop_column('accounts', 'is_trading')
    op.drop_column('accounts', 'direct_fallback')
