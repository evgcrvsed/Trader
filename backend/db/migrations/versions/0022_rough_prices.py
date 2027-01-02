"""Цены, которые прочитали гости в чужой валюте: искать по ним можно, а торговать нельзя"""

import sqlalchemy as sa
from alembic import op

revision = '0022'
down_revision = '0021'


def upgrade() -> None:
    op.add_column('prices', sa.Column('is_rough', sa.Boolean(), nullable=False, server_default='false'))
    op.execute("UPDATE prices SET is_rough = true WHERE checked_at > now() - interval '1 hour'")  # их могли прочитать и гости


def downgrade() -> None:
    op.drop_column('prices', 'is_rough')
