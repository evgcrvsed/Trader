"""Сами продажи предметов за год и сколько бы мы на них заработали"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0011'
down_revision = '0010'


def upgrade() -> None:
    op.add_column('market_items', sa.Column('history', JSONB(), nullable=True))
    op.add_column('market_items', sa.Column('trades', sa.Integer(), nullable=True))
    op.add_column('market_items', sa.Column('trades_profit', sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column('market_items', 'trades_profit')
    op.drop_column('market_items', 'trades')
    op.drop_column('market_items', 'history')
