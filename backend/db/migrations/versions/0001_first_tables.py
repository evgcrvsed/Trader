"""Первые таблицы"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0001'
down_revision = None


def upgrade() -> None:
    op.create_table(
        'ignored_items',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('market_hash_name', sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('market_hash_name'),
    )
    op.create_table(
        'parsed_games',
        sa.Column('app_id', sa.String(length=20), nullable=False),
        sa.Column('parsed_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('app_id'),
    )
    op.create_table(
        'proxies',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('url', sa.Text(), nullable=False),
        sa.Column('is_working', sa.Boolean(), nullable=True),
        sa.Column('latency', sa.Integer(), nullable=True),
        sa.Column('error', sa.Text(), nullable=True),
        sa.Column('checked_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_table(
        'settings',
        sa.Column('name', sa.String(length=50), nullable=False),
        sa.Column('value', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.PrimaryKeyConstraint('name'),
    )
    op.create_table(
        'sniper_items',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('url', sa.Text(), nullable=False),
        sa.Column('game_id', sa.String(length=20), nullable=False),
        sa.Column('context_id', sa.String(length=20), nullable=False),
        sa.Column('item_name', sa.Text(), nullable=True),
        sa.Column('item_nameid', sa.BigInteger(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('in_trash', sa.Boolean(), nullable=False),
        sa.Column('buy_order', sa.Integer(), nullable=False),
        sa.Column('buy_order_id', sa.String(length=30), nullable=False),
        sa.Column('market_buy', sa.Integer(), nullable=True),
        sa.Column('market_sell', sa.Integer(), nullable=True),
        sa.Column('kf', sa.Float(), nullable=True),
        sa.Column('checked_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('url'),
    )
    op.create_index(op.f('ix_sniper_items_in_trash'), 'sniper_items', ['in_trash'], unique=False)
    op.create_table(
        'accounts',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('login', sa.Text(), nullable=False),
        sa.Column('steam_id', sa.String(length=20), nullable=False),
        sa.Column('password', sa.Text(), nullable=False),
        sa.Column('shared_secret', sa.Text(), nullable=False),
        sa.Column('identity_secret', sa.Text(), nullable=False),
        sa.Column('proxy_id', sa.Integer(), nullable=True),
        sa.Column('auto_proxy', sa.Boolean(), nullable=False),
        sa.Column('cookies', sa.Text(), nullable=True),
        sa.Column('balance', sa.Integer(), nullable=True),
        sa.Column('checked_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['proxy_id'], ['proxies.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('login'),
    )
    op.create_table(
        'parsed_items',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('app_id', sa.String(length=20), nullable=False),
        sa.Column('url', sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(['app_id'], ['parsed_games.app_id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('url'),
    )
    op.create_index(op.f('ix_parsed_items_app_id'), 'parsed_items', ['app_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_parsed_items_app_id'), table_name='parsed_items')
    op.drop_table('parsed_items')
    op.drop_table('accounts')
    op.drop_index(op.f('ix_sniper_items_in_trash'), table_name='sniper_items')
    op.drop_table('sniper_items')
    op.drop_table('settings')
    op.drop_table('proxies')
    op.drop_table('parsed_games')
    op.drop_table('ignored_items')
