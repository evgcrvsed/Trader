from bots.base import BaseBot
from services.order import OrderService
from steam.client import SteamClient
from steam.exceptions import ApiException


class CancelerBot(BaseBot):
    """Снимает с маркета все лоты и заявки. Кроме заявок закупки: их тысячи, и лишние она снимает сама."""

    name = 'Уборщик'

    def __init__(self, steam: SteamClient, orders: OrderService) -> None:
        super().__init__(steam)
        self.orders = orders

    def process(self) -> None:
        self.show('Снимаю с маркета всё, что стоит')
        lots = self.steam.market.get_my_lots()
        mine = {order.order_id for order in self.orders.get_standing()}
        orders = [order for order in self.steam.market.get_my_orders()[0] if order.order_id not in mine]
        self.log.info('Снимаю всё с маркета: лотов %d, заявок %d', len(lots), len(orders))
        refused = 0
        for cancel, number in (
            *((self.steam.market.cancel_lot, lot.listing_id) for lot in lots),
            *((self.steam.market.cancel_order, order.order_id) for order in orders),
        ):
            try:
                cancel(number)
            except ApiException:  # например, предмет только что купили
                refused += 1
        self.log.info('Готово, не снялось: %d', refused)
