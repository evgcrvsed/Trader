"""Сколько дней после покупки предмет нельзя продать"""

import sqlalchemy as sa
from alembic import op

revision = '0030'
down_revision = '0029'


def upgrade() -> None:
    op.add_column('deals', sa.Column('hold_days', sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column('deals', 'hold_days')
