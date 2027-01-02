"""Номер, по которому игру кладут в корзину Steam"""

import sqlalchemy as sa
from alembic import op

revision = '0024'
down_revision = '0023'


def upgrade() -> None:
    op.add_column('card_offers', sa.Column('package_id', sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column('card_offers', 'package_id')
