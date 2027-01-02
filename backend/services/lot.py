from datetime import UTC, datetime

from db.session import get_db
from domain.sales import get_fair_price
from repositories.lot import LotRepository
from schemas.lot import LotRead
from steam.schemas import InventoryItem, Lot


class LotService:
    """Помнит выставленные лоты, чтобы кабинет показывал их, не спрашивая Steam."""

    def get_all(self) -> list[LotRead]:
        with get_db() as session:
            lots = []
            for lot, price, item in LotRepository(session).get_sorted():
                shown = LotRead.model_validate(lot)
                if price:
                    shown.best_order, shown.orders_count = price.buy_order, price.orders_count
                if item:
                    shown.sold, shown.usual_price = item.sold, get_fair_price(item.usual_price, item.year_price)
                lots.append(shown)
            return lots

    def replace_all(self, account_id: int, lots: list[Lot]) -> None:
        """Приводит список к тому, что сейчас на маркете."""
        rows = [
            {
                'listing_id': lot.listing_id,
                'account_id': account_id,
                'app_id': lot.app_id,
                'name': lot.name,
                **lot.look.model_dump(),
                'price': lot.price,
                'seller_price': lot.seller_price,
                'is_waiting': lot.is_waiting,
                'listed_at': lot.listed_at,
            }
            for lot in lots
        ]
        with get_db() as session:
            LotRepository(session).replace_all(account_id, rows)

    def add(self, account_id: int, listing_id: str, item: InventoryItem, price: int, seller_price: int, is_waiting: bool) -> None:
        row = {
            'listing_id': listing_id,
            'account_id': account_id,
            'app_id': item.app_id,
            'name': item.name,
            **item.look.model_dump(),
            'price': price,
            'seller_price': seller_price,
            'is_waiting': is_waiting,
            'listed_at': datetime.now(UTC),
        }
        with get_db() as session:
            LotRepository(session).add_missing([row])

    def remove(self, listing_id: str) -> None:
        with get_db() as session:
            LotRepository(session).remove(listing_id)

    def set_confirmed(self, listing_ids: set[str]) -> None:
        with get_db() as session:
            LotRepository(session).set_confirmed(listing_ids)
