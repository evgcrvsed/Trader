"""Карточки: владелец сам решает, в какой игре их выбивать, и видит её превью"""

import sqlalchemy as sa
from alembic import op

revision = '0018'
down_revision = '0017'


def upgrade() -> None:
    op.add_column('card_games', sa.Column('is_allowed', sa.Boolean(), nullable=True))
    op.add_column('card_games', sa.Column('image', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('card_games', 'image')
    op.drop_column('card_games', 'is_allowed')
