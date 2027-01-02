from datetime import UTC, datetime, timedelta

from db.session import get_db
from domain.couriers import HAMMER, CourierDeal, estimate
from repositories.courier import CourierLotRepository, CourierPurchaseRepository, CourierRepository
from repositories.ignored_item import IgnoredItemRepository
from repositories.market_item import MarketItemRepository
from schemas.courier import CourierLotRead, CourierPurchaseRead
from services.market_item import MarketItemService
from steam.models import GameOptions
from steam.schemas import FoundItem, ItemLook, MarketLot, WalletInfo

APP_ID = GameOptions.DOTA2.app_id
KEEP = timedelta(days=365)  # купленного курьера продавец не трогает: сначала владелец вынет гемы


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

    def get_look(self, name: str) -> ItemLook:
        with get_db() as session:
            courier = CourierRepository(session).get_by_id(name)
            return ItemLook(title=name, icon=courier.icon if courier else '')

    def mark_checked(self, name: str) -> None:
        with get_db() as session:
            CourierRepository(session).update(name, checked_at=datetime.now(UTC))

    def save_lots(self, name: str, lots: list[MarketLot]) -> None:
        """Без гемов курьер не нужен: такие лоты не храним, а если гемов нет ни в одном, больше его и не смотрим."""
        rows = {
            lot.listing_id: {'listing_id': lot.listing_id, 'courier': name, 'price': lot.price, 'fee': lot.fee, 'gems': lot.gems}
            for lot in lots if lot.gems
        }
        with get_db() as session:
            CourierLotRepository(session).replace(name, list(rows.values()))
            if lots:
                CourierRepository(session).update(name, has_gems=any(lot.gems for lot in lots))

    def mark_announced(self, deals: list[CourierDeal]) -> None:
        with get_db() as session:
            CourierLotRepository(session).mark_announced([deal.lot.listing_id for deal in deals])

    # Покупки

    def count_bought(self, since: datetime) -> int:
        with get_db() as session:
            return CourierPurchaseRepository(session).count_since(since)

    def get_bought(self) -> list[CourierPurchaseRead]:
        with get_db() as session:
            return [CourierPurchaseRead.model_validate(row) for row in CourierPurchaseRepository(session).get_newest_first()]

    def add_bought(self, lot: CourierLotRead) -> None:
        """Записываем до покупки: если ответ Steam потеряется, второй раз не купим и самого курьера не продадим."""
        now = datetime.now(UTC)
        with get_db() as session:
            row = {'listing_id': lot.listing_id, 'courier': lot.courier, 'icon': lot.icon, 'price': lot.price, 'gems': lot.gems}
            CourierPurchaseRepository(session).add_missing([row])
            shown = {'title': lot.courier, 'kind': 'Купил ради гемов', 'icon': lot.icon}
            IgnoredItemRepository(session).save(lot.courier, {'app_id': APP_ID, **shown, 'price': lot.price, 'until': now + KEEP})

    def delete_bought(self, listing_id: str) -> None:
        """Убирает из списка и, если таких больше нет, разрешает продавцу этого курьера продать."""
        with get_db() as session:
            purchases = CourierPurchaseRepository(session)
            if purchase := purchases.get_by_id(listing_id):
                purchases.delete(purchase)
                session.flush()
                if all(other.courier != purchase.courier for other in purchases.get_all()):
                    IgnoredItemRepository(session).forget(APP_ID, purchase.courier)

    # Расчёт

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
