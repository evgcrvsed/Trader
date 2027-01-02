from collections.abc import Callable, Iterable

from bots.base import BaseBot
from services.order import OrderService
from steam.client import SteamClient
from steam.exceptions import ApiException


class CancelerBot(BaseBot):
    """Снимает с маркета все лоты и заявки. Кроме заявок закупки: их тысячи, и лишние она снимает сама."""

    name = 'Уборщик'
    is_interrupted = False  # снимать начали, но не закончили

    def __init__(self, steam: SteamClient, orders: OrderService) -> None:
        super().__init__(steam)
        self.orders = orders

    def process(self) -> None:
        CancelerBot.is_interrupted = True
        self.show('Снимаю с маркета всё, что стоит')
        lots = self.steam.market.get_my_lots()
        self.log.info('Снимаю с маркета лоты: %d', len(lots))
        refused = self._cancel(self.steam.market.cancel_lot, (lot.listing_id for lot in lots))
        seen = {order.order_id for order in self.orders.get_standing()}
        is_whole = False
        while not is_whole:  # за раз Steam показывает не все заявки
            orders, is_whole = self.steam.market.get_my_orders()
            fresh = [order.order_id for order in orders if order.order_id not in seen]
            if not fresh:
                break
            self.log.info('Снимаю заявки: %d', len(fresh))
            refused += self._cancel(self.steam.market.cancel_order, fresh)
            seen.update(fresh)
        self.log.info('Готово, не снялось: %d', refused)
        CancelerBot.is_interrupted = False

    @staticmethod
    def _cancel(cancel: Callable[[str], None], numbers: Iterable[str]) -> int:
        """Возвращает, сколько снять не вышло."""
        refused = 0
        for number in numbers:
            try:
                cancel(number)
            except ApiException:  # например, предмет только что купили
                refused += 1
        return refused
