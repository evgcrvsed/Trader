from datetime import UTC, datetime, timedelta

from db.session import get_db
from repositories.price import PriceRepository
from steam.client import SteamClient
from steam.schemas import OrderBook


class PriceService:
    """Цены предметов с памятью: пока цена свежая, берём её из базы, а не у Steam."""

    def __init__(self, steam: SteamClient, lifetime: timedelta) -> None:
        self.steam = steam
        self.lifetime = lifetime

    def get(self, app_id: str, name: str, lifetime: timedelta | None = None) -> OrderBook | None:
        since = datetime.now(UTC) - (lifetime or self.lifetime)
        with get_db() as session:
            saved = PriceRepository(session).get_fresh(app_id, name, since)
            if saved:
                return OrderBook.model_validate(saved, from_attributes=True)
        return self.load(app_id, name)

    def load(self, app_id: str, name: str) -> OrderBook | None:
        """Цена прямо сейчас, даже если недавно её уже спрашивали."""
        book = self.steam.market.get_order_book(app_id, name)
        if book:
            with get_db() as session:
                PriceRepository(session).save(app_id, name, book.model_dump() | {'checked_at': datetime.now(UTC)})
        return book
