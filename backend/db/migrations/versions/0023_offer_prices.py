"""Когда кончится скидка на игру и как менялась её цена"""

import sqlalchemy as sa
from alembic import op

revision = '0023'
down_revision = '0022'


def upgrade() -> None:
    op.add_column('card_offers', sa.Column('ends_at', sa.DateTime(timezone=True), nullable=True))
    op.create_table(
        'offer_prices',
        sa.Column('offer_id', sa.Text(), primary_key=True),
        sa.Column('since', sa.DateTime(timezone=True), primary_key=True),
        sa.Column('price', sa.Integer(), nullable=False),
        sa.Column('discount', sa.Integer(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('offer_prices')
    op.drop_column('card_offers', 'ends_at')
