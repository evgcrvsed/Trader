"""Купленные ради гемов курьеры"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0014'
down_revision = '0013'


def upgrade() -> None:
    op.create_table(
        'courier_purchases',
        sa.Column('listing_id', sa.String(30), primary_key=True),
        sa.Column('courier', sa.Text(), nullable=False),
        sa.Column('icon', sa.Text(), server_default='', nullable=False),
        sa.Column('price', sa.Integer(), nullable=False),
        sa.Column('gems', JSONB(), nullable=False),
        sa.Column('bought_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.add_column('courier_lots', sa.Column('fee', sa.Integer(), server_default='0', nullable=False))


def downgrade() -> None:
    op.drop_column('courier_lots', 'fee')
    op.drop_table('courier_purchases')
