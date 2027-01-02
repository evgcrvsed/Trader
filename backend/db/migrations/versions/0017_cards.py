"""Выбивание карточек: игры с карточками и вход, каким пользуется клиент Steam"""

import sqlalchemy as sa
from alembic import op

revision = '0017'
down_revision = '0016'


def upgrade() -> None:
    op.add_column('accounts', sa.Column('client_token', sa.Text(), nullable=True))
    op.create_table(
        'card_games',
        sa.Column('account_id', sa.Integer(), sa.ForeignKey('accounts.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('app_id', sa.String(10), primary_key=True),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('drops_left', sa.Integer(), nullable=False),
        sa.Column('dropped', sa.Integer(), server_default='0', nullable=False),
        sa.Column('hours', sa.Float(), nullable=False),
        sa.Column('refund_until', sa.DateTime(timezone=True), nullable=True),
        sa.Column('skip_until', sa.DateTime(timezone=True), nullable=True),
        sa.Column('checked_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('card_games')
    op.drop_column('accounts', 'client_token')
