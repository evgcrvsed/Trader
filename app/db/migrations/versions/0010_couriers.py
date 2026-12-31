"""Курьеры Dota 2 с гемами и продажи предметов за год"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0010'
down_revision = '0009'


def upgrade() -> None:
    op.create_table(
        'couriers',
        sa.Column('name', sa.Text(), primary_key=True),
        sa.Column('icon', sa.Text(), server_default='', nullable=False),
        sa.Column('listed_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('checked_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        'courier_lots',
        sa.Column('listing_id', sa.String(30), primary_key=True),
        sa.Column('courier', sa.Text(), sa.ForeignKey('couriers.name', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('price', sa.Integer(), nullable=False),
        sa.Column('gems', JSONB(), nullable=False),
        sa.Column('found_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.add_column('market_items', sa.Column('sold_year', sa.Integer(), nullable=True))
    op.add_column('market_items', sa.Column('year_price', sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column('market_items', 'year_price')
    op.drop_column('market_items', 'sold_year')
    op.drop_table('courier_lots')
    op.drop_table('couriers')
