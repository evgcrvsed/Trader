"""Ник и аватар аккаунта: по ним видно, что бот действительно вошёл"""

import sqlalchemy as sa
from alembic import op

revision = '0019'
down_revision = '0018'


def upgrade() -> None:
    op.add_column('accounts', sa.Column('nickname', sa.Text(), nullable=False, server_default=''))
    op.add_column('accounts', sa.Column('avatar', sa.Text(), nullable=False, server_default=''))


def downgrade() -> None:
    op.drop_column('accounts', 'avatar')
    op.drop_column('accounts', 'nickname')
