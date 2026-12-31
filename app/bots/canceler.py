from bots.base import BaseBot


class CancelerBot(BaseBot):
    """Снимает с маркета все лоты и заявки. Запускается один раз, при старте."""

    name = 'Уборщик'

    def process(self) -> None:
        listings = self.steam.market.get_my_market_listings()
        self.log.info(
            'Снимаю всё с маркета: лотов %d, заявок %d', len(listings.sell_listings), len(listings.buy_orders),
        )

        for listing_id in listings.sell_listings:
            self.steam.market.cancel_sell_order(listing_id)
            self.log.debug('Снял лот %s', listing_id)

        for order_id in listings.buy_orders:
            self.steam.market.cancel_buy_order(order_id)
            self.log.debug('Снял заявку %s', order_id)

        self.log.info('Готово, маркет чист')
