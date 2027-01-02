"""В каком инвентаре лежит купленное"""

import sqlalchemy as sa
from alembic import op

revision = '0027'
down_revision = '0026'


def upgrade() -> None:
    op.add_column('deals', sa.Column('context_id', sa.String(20), server_default='', nullable=False))


def downgrade() -> None:
    op.drop_column('deals', 'context_id')
