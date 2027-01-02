"""Перепродажу проверяем прошлым годом, а парсер начинает не с самых частых предметов"""

import sqlalchemy as sa
from alembic import op

revision = '0015'
down_revision = '0014'


def upgrade() -> None:
    op.drop_column('market_items', 'cheap_price')
    op.drop_column('market_items', 'low_price')
    op.add_column('parsed_games', sa.Column('first', sa.Integer(), server_default='0', nullable=False))


def downgrade() -> None:
    op.drop_column('parsed_games', 'first')
    op.add_column('market_items', sa.Column('low_price', sa.Integer(), nullable=True))
    op.add_column('market_items', sa.Column('cheap_price', sa.Integer(), nullable=True))
