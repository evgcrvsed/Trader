"""Примерные цены карточек: по ним видно, какие игры распродажи проверять на маркете первыми"""

import sqlalchemy as sa
from alembic import op

revision = '0021'
down_revision = '0020'


def upgrade() -> None:
    op.create_table(
        'card_averages',
        sa.Column('app_id', sa.String(10), primary_key=True),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('size', sa.Integer(), nullable=False),
        sa.Column('income', sa.Integer(), nullable=False),
    )
    op.execute('DELETE FROM card_offers')  # список скидок бот прочитает заново, уже вместе с примерными ценами


def downgrade() -> None:
    op.drop_table('card_averages')
