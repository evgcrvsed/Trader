"""Игры со скидкой, которые окупятся карточками, и когда выпала последняя карточка"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0020'
down_revision = '0019'


def upgrade() -> None:
    op.add_column('card_games', sa.Column('dropped_at', sa.DateTime(timezone=True), nullable=True))
    # Раньше название хранилось с припиской «(скины оружия)», теперь её добавляет сам бот на нужном языке
    op.execute("UPDATE parsed_games SET title = 'Team Fortress 2' WHERE app_id = '440' AND title <> ''")
    op.create_table(
        'card_offers',
        sa.Column('id', sa.Text(), primary_key=True),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('image', sa.Text(), nullable=False, server_default=''),
        sa.Column('price', sa.Integer(), nullable=False),
        sa.Column('discount', sa.Integer(), nullable=False),
        sa.Column('app_ids', postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column('seen_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        'card_sets',
        sa.Column('app_id', sa.String(10), primary_key=True),
        sa.Column('cards', postgresql.JSONB(), nullable=False),
        sa.Column('size', sa.Integer(), nullable=False),
        sa.Column('income', sa.Integer(), nullable=False),
        sa.Column('checked_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        'owned_games',
        sa.Column('account_id', sa.Integer(), sa.ForeignKey('accounts.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('app_id', sa.String(10), primary_key=True),
    )


def downgrade() -> None:
    op.drop_table('owned_games')
    op.drop_table('card_sets')
    op.drop_table('card_offers')
    op.drop_column('card_games', 'dropped_at')
