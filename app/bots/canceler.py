from bots.base import BaseBot
from steam.exceptions import ApiException


class CancelerBot(BaseBot):
    """Снимает с маркета все лоты и заявки."""

    name = 'Уборщик'

    def process(self) -> None:
        lots = self.steam.market.get_my_lots()
        orders = self.steam.market.get_my_orders()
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
