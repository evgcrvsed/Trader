"""До какого времени Steam просил прокси не частить"""

import sqlalchemy as sa
from alembic import op

revision = '0028'
down_revision = '0027'


def upgrade() -> None:
    op.add_column('proxies', sa.Column('refused_until', sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column('proxies', 'refused_until')
