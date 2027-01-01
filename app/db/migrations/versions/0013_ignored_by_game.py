"""В разных играх бывают предметы с одинаковым названием, игнор у каждого свой"""

from alembic import op

revision = '0013'
down_revision = '0012'


def upgrade() -> None:
    op.drop_constraint('ignored_items_market_hash_name_key', 'ignored_items')
    op.create_unique_constraint('ignored_items_app_id_market_hash_name_key', 'ignored_items', ['app_id', 'market_hash_name'])


def downgrade() -> None:
    op.drop_constraint('ignored_items_app_id_market_hash_name_key', 'ignored_items')
    op.create_unique_constraint('ignored_items_market_hash_name_key', 'ignored_items', ['market_hash_name'])
