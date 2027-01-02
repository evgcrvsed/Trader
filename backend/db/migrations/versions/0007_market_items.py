"""Парсер хранит сами предметы с продажами, а не ссылки на них"""

from urllib.parse import unquote

import sqlalchemy as sa
from alembic import op

revision = '0007'
down_revision = '0006'


def upgrade() -> None:
    items = op.create_table(
        'market_items',
        sa.Column('app_id', sa.String(20), primary_key=True),
        sa.Column('name', sa.Text(), primary_key=True),
        sa.Column('title', sa.Text(), server_default='', nullable=False),
        sa.Column('kind', sa.Text(), server_default='', nullable=False),
        sa.Column('icon', sa.Text(), server_default='', nullable=False),
        sa.Column('sold', sa.Integer(), nullable=True),
        sa.Column('usual_price', sa.Integer(), nullable=True),
        sa.Column('sold_checked_at', sa.DateTime(timezone=True), nullable=True),
    )
    # Из старых ссылок остаются названия предметов, цены к ним парсер соберёт сам
    links = op.get_bind().execute(sa.text('SELECT app_id, url FROM parsed_items')).all()
    names = {(link.app_id, unquote(link.url.rsplit('/', 1)[1])) for link in links}
    if names:
        op.bulk_insert(items, [{'app_id': app_id, 'name': name} for app_id, name in sorted(names)])
    op.drop_table('parsed_items')

    op.add_column('parsed_games', sa.Column('title', sa.Text(), server_default='', nullable=False))
    op.add_column('parsed_games', sa.Column('total', sa.Integer(), server_default='0', nullable=False))
    op.add_column('parsed_games', sa.Column('next_start', sa.Integer(), server_default='0', nullable=False))
    op.alter_column('parsed_games', 'parsed_at', nullable=True, server_default=None)
    op.execute('UPDATE parsed_games SET parsed_at = NULL')


def downgrade() -> None:
    raise NotImplementedError('Назад только из копии базы: ссылки на предметы заменены названиями')
