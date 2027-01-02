from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class Order(Base):
    """Заявки на покупку, которые поставил бот. Закрытые храним: по ним видно, какие покупки его."""

    __tablename__ = 'orders'
    __table_args__ = (  # две заявки на один предмет — это две покупки вместо одной
        Index('ix_orders_standing', 'account_id', 'app_id', 'name', unique=True, postgresql_where=text('closed_at IS NULL')),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey('accounts.id', ondelete='CASCADE'))
    app_id: Mapped[str] = mapped_column(String(10))
    name: Mapped[str] = mapped_column(Text)
    price: Mapped[int]  # сколько мы готовы заплатить
    best_order: Mapped[int]  # сколько давали другие, когда мы её ставили: пригодится, чтобы понять, какие заявки срабатывают
    order_id: Mapped[str | None] = mapped_column(String(30))  # номер в Steam. Пусто — ответа ещё не было
    placed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # исполнилась или снята
