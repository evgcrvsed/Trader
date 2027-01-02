"""Осторожная цена предмета: по ней он уйдёт, даже если немного подешевеет"""

import sqlalchemy as sa
from alembic import op

revision = '0008'
down_revision = '0007'


def upgrade() -> None:
    op.add_column('market_items', sa.Column('low_price', sa.Integer(), nullable=True))
    op.execute('UPDATE market_items SET sold_checked_at = NULL')  # парсер узнает продажи заново, уже с новой ценой


def downgrade() -> None:
    op.drop_column('market_items', 'low_price')
