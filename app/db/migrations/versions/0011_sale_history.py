"""Сами продажи предметов за год: по ним можно проверить любую идею, не спрашивая Steam заново"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0011'
down_revision = '0010'


def upgrade() -> None:
    op.add_column('market_items', sa.Column('history', JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column('market_items', 'history')
