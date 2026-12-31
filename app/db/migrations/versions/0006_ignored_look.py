"""Картинки и названия для страницы игнора"""

import sqlalchemy as sa
from alembic import op

revision = '0006'
down_revision = '0005'

COLUMNS = ('app_id', 'title', 'kind', 'icon')


def upgrade() -> None:
    for name in COLUMNS:
        op.add_column('ignored_items', sa.Column(name, sa.Text(), server_default='', nullable=False))
    op.execute("""
        UPDATE ignored_items SET
            app_id = inventories.app_id,
            title = item.value -> 'look' ->> 'title',
            kind = item.value -> 'look' ->> 'kind',
            icon = item.value -> 'look' ->> 'icon'
        FROM inventories, jsonb_each(inventories.items) AS item
        WHERE item.value ->> 'name' = ignored_items.market_hash_name
    """)


def downgrade() -> None:
    for name in COLUMNS:
        op.drop_column('ignored_items', name)
