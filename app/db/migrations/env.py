from alembic import context

from core.crypto import EncryptedText
from models import Base


def render_item(kind: str, item, autogen_context) -> str | bool:
    """Зашифрованные поля в базе — обычный текст, миграциям незачем зависеть от шифрования."""
    return 'sa.Text()' if kind == 'type' and isinstance(item, EncryptedText) else False


context.configure(
    connection=context.config.attributes['connection'],
    target_metadata=Base.metadata,
    compare_type=True,
    render_item=render_item,
)

with context.begin_transaction():
    context.run_migrations()
