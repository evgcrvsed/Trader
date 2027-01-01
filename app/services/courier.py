from datetime import UTC, datetime

from db.session import get_db
from domain.couriers import HAMMER, CourierDeal, estimate
from repositories.courier import CourierLotRepository, CourierRepository
from repositories.market_item import MarketItemRepository
from schemas.courier import CourierLotRead
from services.market_item import MarketItemService
from steam.models import GameOptions
from steam.schemas import FoundItem, MarketLot, WalletInfo

APP_ID = GameOptions.DOTA2.app_id


class CourierService:
    """Помнит курьеров и их лоты. Цены гемов лежат там же, где цены остальных предметов Dota 2."""

    def is_list_old(self, since: datetime) -> bool:
        with get_db() as session:
            listed_at = CourierRepository(session).get_last_listed()
            return listed_at is None or listed_at < since

    def save_list(self, found: list[FoundItem]) -> None:
        with get_db() as session:
            CourierRepository(session).replace_list({item.name: item.look.icon for item in found}, datetime.now(UTC))

    def next_courier(self, since: datetime) -> str | None:
        with get_db() as session:
            return CourierRepository(session).get_next(since)

    def mark_checked(self, name: str) -> None:
        with get_db() as session:
            CourierRepository(session).update(name, checked_at=datetime.now(UTC))

    def save_lots(self, name: str, lots: list[MarketLot]) -> None:
        """Без гемов курьер не нужен: такие лоты не храним, а если гемов нет ни в одном, больше его и не смотрим."""
        rows = {
            lot.listing_id: {'listing_id': lot.listing_id, 'courier': name, 'price': lot.price, 'gems': lot.gems}
            for lot in lots if lot.gems
        }
        with get_db() as session:
            CourierLotRepository(session).replace(name, list(rows.values()))
            if lots:
                CourierRepository(session).update(name, has_gems=any(lot.gems for lot in lots))

    def mark_announced(self, deals: list[CourierDeal]) -> None:
        with get_db() as session:
            CourierLotRepository(session).mark_announced([deal.lot.listing_id for deal in deals])

    def next_gem(self, since: datetime) -> str | None:
        """Гем или молот, цену которого давно не узнавали."""
        with get_db() as session:
            needed = CourierLotRepository(session).get_gems() | {HAMMER}
            return min(needed - MarketItemRepository(session).get_with_sales(APP_ID, since), default=None)

    def get_counts(self) -> tuple[int, int]:
        """Сколько курьеров проверено и сколько всего."""
        with get_db() as session:
            couriers = [courier for courier in CourierRepository(session).get_all() if courier.has_gems is not False]
            return sum(courier.checked_at is not None for courier in couriers), len(couriers)

    def get_deals(self, wallet: WalletInfo) -> list[CourierDeal]:
        """Все лоты с расчётом, сначала самые выгодные."""
        items = {item.name: item for item in MarketItemService().get_priced(APP_ID)}
        with get_db() as session:
            lots = []
            for lot, icon in CourierLotRepository(session).get_with_icons():
                lots.append(CourierLotRead.model_validate(lot).model_copy(update={'icon': icon}))
        deals = [estimate(lot, items, wallet) for lot in lots]
        return sorted(deals, key=lambda deal: (deal.profit, deal.full_profit), reverse=True)
