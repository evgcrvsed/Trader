"""Игры, у которых есть предметы на маркете"""

import sqlalchemy as sa
from alembic import op

revision = '0026'
down_revision = '0025'


def upgrade() -> None:
    op.create_table(
        'market_games',
        sa.Column('app_id', sa.String(20), primary_key=True),
        sa.Column('title', sa.Text(), nullable=False),
        sa.Column('items', sa.Integer(), nullable=True),
        sa.Column('seen_at', sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('market_games')
