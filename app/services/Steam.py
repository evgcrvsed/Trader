from steampy.client import SteamClient
from steampy.models import GameOptions

from utils.functions import DataBase

from core import config


import time

import os, pickle

class Steam:
    def __init__(self, username, password, steamid, shared_secret, identity_secret, api_key=None):
        self.client: SteamClient = SteamClient(api_key=api_key if api_key else 'shared_secret')
        self.username = username
        self.password = password
        self.steamid = steamid
        self.shared_secret = shared_secret
        self.identity_secret = identity_secret

    def auth(self, new=True):
        file_path = f'data/{self.username}.pkl'

        if new and os.path.exists(file_path):
            os.remove(file_path)

        if not os.path.exists(file_path):
            print('Авторизация...')
            # return
            steam_json = {
                'username': self.username,
                'nickname': self.username,
                'password': self.password,
                'steamid': self.steamid,
                'shared_secret': self.shared_secret,
                'identity_secret': self.identity_secret,
            }
            db = DataBase(f'{self.username}')
            db.set_data(steam_json)
            self.client.login(self.username, self.password, f'data/{self.username}.json')
            os.remove(f'data/{self.username}.json')

            with open(file_path, 'wb') as f:
                pickle.dump(self.client, f)
        else:
            with open(file_path, 'rb') as f:
                self.client = pickle.load(f)
            with open(file_path, 'wb') as f:
                pickle.dump(self.client, f)

        try:
            balance = self.client.get_wallet_balance()
            # print(balance)
            # input(self.client.get_my_g_rgWalletInfo())
            self.g_rgWalletInfo = self.get_my_g_rgWalletInfo()
            return self.client.get_my_g_rgWalletInfo()
        except Exception:
            import traceback
            traceback.print_exc()
            print('Не получилось авторизоваться, надо перезайти...')

            os.remove(file_path)
            exit(0)

    def get_inventory(self, game: GameOptions) -> dict:
        return self.client.get_my_inventory(game=game)

    def get_item_price(self, appid, contextid, item_hash_name: str) -> int:
        return self.client.market.multibuy(appid, contextid, item_hash_name)

    def parse_game(self, appid, count):
        return self.client.market.get_game(appid, count)

    def get_item_id(self, url):
        return self.client.market.get_item_id(url)

    def get_item_itemordershistogram(self, item_nameid):
        return self.client.market.itemordershistogram(item_nameid)

    def get_item_orderbook(self, url):
        return self.client.market.orderbook(url)

    def get_my_market_listings(self):
        return self.client.market.get_my_market_listings()

    def get_my_g_rgWalletInfo(self):
        return self.client.get_my_g_rgWalletInfo()

    def get_item_price_from_total(self, nTotal: int, publisher_fee_percent: float = None) -> int:
        """Максимальная цена продавца, при которой покупатель заплатит не больше nTotal.

        Прямая формула Steam (цена продавца -> цена покупателя) однозначна и
        проверяема. Обратная — нет: когда упирается минимальная комиссия, шаг в
        одну копейку по цене продавца перестаёт давать шаг в копейку по цене
        покупателя, и итеративный подбор промахивается. Поэтому считаем прямую,
        а нужную цену находим бинарным поиском по ней.
        """
        wallet = getattr(self, 'g_rgWalletInfo', None) or self.get_my_g_rgWalletInfo()
        if not wallet:
            raise RuntimeError('Не получили g_rgWalletInfo — считать комиссию не по чему')
        self.g_rgWalletInfo = wallet

        fee_percent = float(wallet.get('wallet_fee_percent', 0.05))
        fee_minimum = int(wallet.get('wallet_fee_minimum', 1))
        fee_base = int(wallet.get('wallet_fee_base', 0))
        market_minimum = int(wallet.get('wallet_market_minimum', 1))
        increment = int(wallet.get('wallet_currency_increment', 1))

        if publisher_fee_percent is None:
            publisher_fee_percent = float(wallet.get('wallet_publisher_fee_percent_default', 0.10))

        def buyer_pays(base: int) -> int:
            # Минимум fee_minimum действует на ОБЕ комиссии по отдельности.
            # Проверено на живых лотах: 241 -> 241+85+85 = 411,
            # 944 -> 944+85+94 = 1123 (там процент от издательской уже больше минимума).
            steam_fee = max(int(base * fee_percent), fee_minimum) + fee_base
            publisher_fee = max(int(base * publisher_fee_percent), fee_minimum) if publisher_fee_percent > 0 else 0
            return base + steam_fee + publisher_fee

        if buyer_pays(market_minimum) > nTotal:
            return market_minimum  # дешевле маркет выставить не даст

        # Ищем максимальный base вида market_minimum + k * increment,
        # при котором покупатель платит не больше nTotal.
        lo, hi = 0, max(0, (nTotal - market_minimum) // increment)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if buyer_pays(market_minimum + mid * increment) <= nTotal:
                lo = mid
            else:
                hi = mid - 1

        return market_minimum + lo * increment
