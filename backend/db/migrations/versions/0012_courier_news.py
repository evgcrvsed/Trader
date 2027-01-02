"""Курьеры без гемов и выгодные лоты, о которых уже написали"""

import sqlalchemy as sa
from alembic import op

revision = '0012'
down_revision = '0011'


def upgrade() -> None:
    op.add_column('couriers', sa.Column('has_gems', sa.Boolean(), nullable=True))
    op.add_column('courier_lots', sa.Column('is_announced', sa.Boolean(), server_default=sa.false(), nullable=False))


def downgrade() -> None:
    op.drop_column('courier_lots', 'is_announced')
    op.drop_column('couriers', 'has_gems')
