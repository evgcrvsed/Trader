from __future__ import annotations

import re
import time
import urllib.parse
from http import HTTPStatus
from typing import TYPE_CHECKING

from bs4 import BeautifulSoup

from steam.exceptions import ApiException, TooManyRequests
from steam.models import Currency, Game, SteamUrl
from steam.parsers import (
    get_assets_from_html,
    get_links_from_search,
    get_listing_id_to_assets_address_from_html,
    get_market_listings_from_html,
    get_market_sell_listings_from_api,
    get_multibuy_price_from_html,
    get_orderbook_from_route_data,
    get_shown_and_total_listings,
    merge_items_with_descriptions_from_listing,
)
from steam.schemas import BuyOrderResult, MarketListings, OrderBook
from steam.utils import login_required

if TYPE_CHECKING:
    from requests import Response

    from steam.confirmations import ConfirmationExecutor
    from steam.session import SteamSession

MARKET_URL = f'{SteamUrl.COMMUNITY_URL}/market'
SEARCH_PAGE_SIZE = 10


class SteamMarket:
    """Маркет: цены, поиск предметов, свои лоты и заявки на покупку."""

    def __init__(self, session: SteamSession, confirmations: ConfirmationExecutor) -> None:
        self.session = session
        self.confirmations = confirmations

    # Цены

    def get_lowest_price(self, app_id: str, context_id: str, item_name: str) -> int:
        """Самый дешёвый лот предмета, в копейках."""
        params = {'appid': app_id, 'contextid': context_id, 'items[]': item_name}
        return get_multibuy_price_from_html(self._get('/multibuy/', params=params).text)

    def get_orders_by_nameid(self, item_nameid: int) -> OrderBook:
        """Старый путь: гистограмма по item_nameid. Дешёвый, но id больше не выдают."""
        params = {'country': 'RU', 'currency': Currency.RUB.value, 'language': 'russian', 'item_nameid': item_nameid}
        return OrderBook.model_validate(self._get('/itemordershistogram', params=params).json())

    def get_orders_by_url(self, url: str) -> OrderBook:
        """Новый путь: стакан с SSR-страницы по appid + имени предмета, item_nameid не нужен."""
        response = self._check_limit(self.session.http.get(url, headers={'x-valve-request-type': 'routeData'}))
        orderbook = get_orderbook_from_route_data(response.text)
        if not orderbook:
            raise ApiException('в ответе нет стакана')
        return OrderBook.model_validate(orderbook)

    def fetch_price(self, item_hash_name: str, game: Game, currency: Currency = Currency.USD, country='PL') -> dict:
        params = {
            'country': country,
            'currency': currency.value,
            'appid': game.app_id,
            'market_hash_name': item_hash_name,
        }
        return self._get('/priceoverview/', params=params).json()

    @login_required
    def fetch_price_history(self, item_hash_name: str, game: Game) -> dict:
        params = {'country': 'PL', 'appid': game.app_id, 'market_hash_name': item_hash_name}
        return self._get('/pricehistory/', params=params).json()

    # Поиск

    def search_links(self, app_id: str, start: int) -> list[str]:
        """Ссылки на лоты игры, страница из SEARCH_PAGE_SIZE штук, от дорогих к дешёвым."""
        params = {
            'query': '',
            'start': start,
            'count': SEARCH_PAGE_SIZE,
            'search_descriptions': 0,
            'sort_column': 'price',
            'sort_dir': 'desc',
            'appid': app_id,
        }
        return get_links_from_search(self._get('/search/render/', params=params).json())

    def get_item_id(self, url: str) -> dict:
        """item_nameid и имя со старой страницы лота. С SSR-страниц Steam его убрал, там вернётся {}."""
        soup = BeautifulSoup(self.session.http.get(url).text, 'html.parser')
        name_tag = soup.find('span', class_='market_listing_item_name')

        for script in soup.find_all('script'):
            if script.string and 'Market_LoadOrderSpread' in script.string:
                match = re.search(r'Market_LoadOrderSpread\(\s*(\d+)\s*\)', script.string)
                if match:
                    return {'id': match.group(1), 'item_name': name_tag.text}
        return {}

    # Свои лоты и заявки

    @login_required
    def get_my_market_listings(self) -> MarketListings:
        response = self._get_listings_page('')
        listings = merge_items_with_descriptions_from_listing(
            get_market_listings_from_html(response.text),
            get_listing_id_to_assets_address_from_html(response.text),
            get_assets_from_html(response.text),
        )

        if counters := get_shown_and_total_listings(response.text):
            shown, total = counters
            if shown < total < 1000:
                paths = [f'/mylistings/render/?query=&start={shown}&count=-1']
            else:
                paths = [f'/mylistings/?query=&start={shown + i}&count=100' for i in range(0, total, 100)]

            for path in paths:
                payload = self._get_listings_page(path).json()
                page = merge_items_with_descriptions_from_listing(
                    get_market_sell_listings_from_api(payload.get('results_html')),
                    get_listing_id_to_assets_address_from_html(payload.get('hovers')),
                    payload.get('assets'),
                )
                listings['sell_listings'].update(page['sell_listings'])

        return MarketListings.model_validate(listings)

    @login_required
    def create_sell_order(self, asset_id: str, game: Game, money_to_receive: str, amount: int) -> dict:
        data = {
            'assetid': asset_id,
            'sessionid': self.session.session_id,
            'contextid': game.context_id,
            'appid': game.app_id,
            'amount': amount,
            'price': money_to_receive,
        }
        headers = {'Referer': f'{SteamUrl.COMMUNITY_URL}/profiles/{self.session.guard["steamid"]}/inventory'}

        response = self.session.http.post(f'{MARKET_URL}/sellitem/', data, headers=headers).json()
        has_pending_confirmation = 'pending confirmation' in response.get('message', '')
        if response.get('needs_mobile_confirmation') or (not response.get('success') and has_pending_confirmation):
            return self.confirmations.confirm_sell_listing(asset_id)

        return response

    @login_required
    def create_buy_order(self, item_name: str, price: int, game: Game) -> BuyOrderResult:
        """Заявка на покупку одной штуки, цена в копейках."""
        data = {
            'sessionid': self.session.session_id,
            'currency': Currency.RUB.value,
            'appid': game.app_id,
            'market_hash_name': item_name,
            'price_total': price,
            'tradefee_tax': '0',
            'quantity': 1,
            'billing_state': '',
            'save_my_address': '0',
            'confirmation': 0,
        }
        headers = {'Referer': f'{MARKET_URL}/listings/{game.app_id}/{urllib.parse.quote(item_name)}'}
        url = f'{MARKET_URL}/createbuyorder/'
        response = self.session.http.post(url, data, headers=headers).json()

        if response.get('success') == 15:
            raise ApiException('Steam не дал создать заявку: нет доступа к маркету (success 15)')

        if self._needs_confirmation(response):
            response = self._confirm_and_repeat(url, data, headers, response)

        return BuyOrderResult.model_validate(response)

    @login_required
    def buy_item(
        self,
        market_name: str,
        market_id: str,
        price: int,
        fee: int,
        game: Game,
        currency: Currency = Currency.USD,
    ) -> dict:
        data = {
            'sessionid': self.session.http.cookies.get_dict('steamcommunity.com')['sessionid'],
            'currency': currency.value,
            'subtotal': price - fee,
            'fee': fee,
            'total': price,
            'quantity': '1',
            'billing_state': '',
            'save_my_address': '0',
            'confirmation': '0',
        }
        headers = {'Referer': f'{MARKET_URL}/listings/{game.app_id}/{urllib.parse.quote(market_name)}'}
        url = f'{MARKET_URL}/buylisting/{market_id}'
        response = self.session.http.post(url, data, headers=headers).json()

        if response.get('wallet_info') and response.get('wallet_info').get('success') == 1:
            return response

        if self._needs_confirmation(response):
            return self._confirm_and_repeat(url, data, headers, response)

        message = response.get('message')
        if not message and response.get('wallet_info'):
            message = response['wallet_info'].get('message')
        raise ApiException(f'Failed to buy item. Steam message: {message}')

    @login_required
    def cancel_sell_order(self, listing_id: str) -> None:
        data = {'sessionid': self.session.session_id}
        headers = {'Referer': f'{MARKET_URL}/'}
        response = self.session.http.post(f'{MARKET_URL}/removelisting/{listing_id}', data=data, headers=headers)
        if response.status_code != HTTPStatus.OK:
            raise ApiException(f'Steam не снял лот {listing_id}: HTTP {response.status_code}')

    @login_required
    def cancel_buy_order(self, order_id: str) -> dict:
        data = {'sessionid': self.session.session_id, 'buy_orderid': order_id}
        headers = {'Referer': MARKET_URL}
        response = self.session.http.post(f'{MARKET_URL}/cancelbuyorder/', data, headers=headers).json()

        if (success := response.get('success')) != 1:
            raise ApiException(f'Steam не снял заявку {order_id}: success {success}')

        return response

    # Общее

    def _get(self, path: str, **kwargs) -> Response:
        return self._check_limit(self.session.http.get(f'{MARKET_URL}{path}', **kwargs))

    @staticmethod
    def _check_limit(response: Response) -> Response:
        if response.status_code == HTTPStatus.TOO_MANY_REQUESTS:
            raise TooManyRequests('слишком много запросов, Steam ответил 429')
        return response

    def _get_listings_page(self, path: str) -> Response:
        response = self.session.http.get(f'{MARKET_URL}{path}')
        if response.status_code != HTTPStatus.OK:
            raise ApiException(f'Steam не отдал список лотов: HTTP {response.status_code}')
        return response

    @staticmethod
    def _needs_confirmation(response: dict) -> bool:
        return bool(response.get('success') == 22 and response.get('confirmation', {}).get('confirmation_id'))

    def _confirm_and_repeat(self, url: str, data: dict, headers: dict, response: dict) -> dict:
        """Steam просит подтвердить покупку в приложении: подтверждаем и повторяем запрос с её id."""
        confirmation_id = response['confirmation']['confirmation_id']
        data['confirmation'] = confirmation_id
        try:
            self.confirmations.confirm_buy_order(confirmation_id)
            time.sleep(1)
            return self.session.http.post(url, data, headers=headers).json()
        except Exception as error:
            raise ApiException(f'не удалось подтвердить покупку: {error}') from error
