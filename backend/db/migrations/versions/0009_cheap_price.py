"""Цена, за которую предмет и правда отдают: по лучшей заявке его иногда не продают месяцами"""

import sqlalchemy as sa
from alembic import op

revision = '0009'
down_revision = '0008'


def upgrade() -> None:
    op.add_column('market_items', sa.Column('cheap_price', sa.Integer(), nullable=True))
    # Прежние цифры посчитаны иначе, поэтому парсер узнает продажи заново и начнёт игры сначала
    op.execute('UPDATE market_items SET sold = NULL, usual_price = NULL, low_price = NULL, sold_checked_at = NULL')
    op.execute('UPDATE parsed_games SET next_start = 0, parsed_at = NULL')


def downgrade() -> None:
    op.drop_column('market_items', 'cheap_price')
