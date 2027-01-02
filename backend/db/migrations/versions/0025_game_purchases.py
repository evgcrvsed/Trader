"""Игры, которые купили ради карточек"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY

revision = '0025'
down_revision = '0024'


def upgrade() -> None:
    op.create_table(
        'game_purchases',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('account_id', sa.Integer(), sa.ForeignKey('accounts.id', ondelete='CASCADE'), nullable=False),
        sa.Column('offer_id', sa.Text(), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('image', sa.Text(), nullable=False),
        sa.Column('app_ids', ARRAY(sa.Text()), nullable=False),
        sa.Column('price', sa.Integer(), nullable=False),
        sa.Column('bought_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('is_auto', sa.Boolean(), nullable=False),
        sa.Column('is_paid', sa.Boolean(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('game_purchases')
