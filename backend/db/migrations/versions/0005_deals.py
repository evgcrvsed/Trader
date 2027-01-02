"""История покупок и продаж"""

import sqlalchemy as sa
from alembic import op

revision = '0005'
down_revision = '0004'


def upgrade() -> None:
    op.create_table(
        'deals',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('account_id', sa.Integer(), sa.ForeignKey('accounts.id', ondelete='CASCADE'), nullable=False),
        sa.Column('listing_id', sa.String(20), nullable=False),
        sa.Column('is_sale', sa.Boolean(), nullable=False),
        sa.Column('made_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('money', sa.Integer(), nullable=False),
        sa.Column('app_id', sa.String(10), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('title', sa.Text(), nullable=False),
        sa.Column('kind', sa.Text(), nullable=False),
        sa.Column('icon', sa.Text(), nullable=False),
        sa.UniqueConstraint('account_id', 'listing_id', 'is_sale', 'made_at'),
    )
    op.add_column('accounts', sa.Column('old_deals_page', sa.Integer(), server_default='2', nullable=True))


def downgrade() -> None:
    op.drop_column('accounts', 'old_deals_page')
    op.drop_table('deals')
