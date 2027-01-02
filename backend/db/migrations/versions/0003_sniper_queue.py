"""Очередь снайпера без трэша: предмет, который не подошёл сегодня, может подойти завтра"""

from urllib.parse import unquote

import sqlalchemy as sa
from alembic import op

revision = '0003'
down_revision = '0002'


def upgrade() -> None:
    op.add_column('sniper_items', sa.Column('name', sa.Text(), nullable=True))
    connection = op.get_bind()
    rows = connection.execute(sa.text('SELECT id, url FROM sniper_items')).all()
    if rows:
        names = [{'item': row.id, 'name': unquote(row.url.rsplit('/', 1)[1])} for row in rows]
        connection.execute(sa.text('UPDATE sniper_items SET name = :name WHERE id = :item'), names)
    op.alter_column('sniper_items', 'name', nullable=False)
    op.create_unique_constraint('sniper_items_game_id_name_key', 'sniper_items', ['game_id', 'name'])

    op.execute("UPDATE sniper_items SET status = 'IDLE' WHERE status = 'AFK'")
    op.create_index('ix_sniper_items_status', 'sniper_items', ['status'])
    op.drop_index('ix_sniper_items_in_trash', 'sniper_items')
    op.drop_column('sniper_items', 'in_trash')


def downgrade() -> None:
    op.add_column('sniper_items', sa.Column('in_trash', sa.Boolean(), server_default=sa.false(), nullable=False))
    op.create_index('ix_sniper_items_in_trash', 'sniper_items', ['in_trash'])
    op.drop_index('ix_sniper_items_status', 'sniper_items')
    op.drop_constraint('sniper_items_game_id_name_key', 'sniper_items')
    op.drop_column('sniper_items', 'name')
