"""Обычная цена предмета за последнюю неделю"""

import sqlalchemy as sa
from alembic import op

revision = '0029'
down_revision = '0028'


def upgrade() -> None:
    op.add_column('market_items', sa.Column('week_price', sa.Integer(), nullable=True))
    # Продажи за год уже лежат в history, поэтому ждать нового сбора незачем
    op.execute("""
        update market_items set week_price = week.price from (
            select app_id, name, percentile_disc(0.5) within group (order by (point ->> 1)::int) as price
            from market_items
            cross join lateral jsonb_array_elements(history) as point
            cross join lateral generate_series(1, least((point ->> 2)::int, 100))
            where sold > 0 and (point ->> 0)::bigint >= extract(epoch from now() - interval '7 days')
            group by app_id, name
        ) as week
        where market_items.app_id = week.app_id and market_items.name = week.name
    """)


def downgrade() -> None:
    op.drop_column('market_items', 'week_price')
