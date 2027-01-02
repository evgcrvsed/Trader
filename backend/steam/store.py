from __future__ import annotations

import json
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from steam.exceptions import ApiException
from steam.models import COUNTRY, SteamUrl
from steam.parsers import get_offers
from steam.schemas import Cart, OffersPage

if TYPE_CHECKING:
    from steam.session import SteamSession

WITH_CARDS = 29  # так в магазине отмечены игры с коллекционными карточками
WITH_PURCHASES = 35  # а так — игры, внутри которых что-то продают
GAMES = 998
KINDS = ('app', 'sub', 'bundle')  # игра, пакет и набор пакетов: так они стоят в адресе магазина, место — номер вида
KIND_FIELDS = {'app': 'appid', 'sub': 'packageid', 'bundle': 'bundleid'}


class SteamStore:
    """Магазин. Лимит запросов у него свой, маркету он не мешает."""

    PAGE_SIZE = 100

    def __init__(self, session: SteamSession) -> None:
        self.session = session

    def get_discounts(self, start: int) -> OffersPage:
        """Игры и наборы с карточками, которые сейчас продают со скидкой: сначала дешёвые, по сто за раз."""
        params = {
            'query': '', 'start': start, 'count': self.PAGE_SIZE, 'specials': 1, 'category1': GAMES, 'category2': WITH_CARDS,
            'sort_by': 'Price_ASC', 'infinite': 1, 'cc': 'ru', 'l': 'russian',
        }
        response = self.session.http.get(f'{SteamUrl.STORE_URL}/search/results/', params=params)
        if not response.ok:
            raise ApiException('Магазин Steam не отдал список скидок: HTTP %s', response.status_code)
        page = response.json()
        return OffersPage(total=page['total_count'], offers=get_offers(page['results_html']))

    def get_details(self, offer_ids: Iterable[str]) -> dict[str, dict[str, Any]]:
        """До какого времени скидка, как положить игру в корзину и продают ли что-то внутри неё. За раз не больше сотни, больше в адрес не помещается.

        offer_ids — как в адресе магазина: app/357070 или sub/66335.
        """
        query = {
            'ids': [{KIND_FIELDS[kind]: int(number)} for kind, number in (offer_id.split('/') for offer_id in offer_ids) if kind in KINDS],
            'context': {'language': 'russian', 'country_code': COUNTRY, 'steam_realm': 1},
            'data_request': {'include_basic_info': True},
        }
        response = self.session.http.get(f'{SteamUrl.API_URL}/IStoreBrowseService/GetItems/v1/', params={'input_json': json.dumps(query)})
        if not response.ok:
            raise ApiException('Магазин Steam не рассказал о скидках: HTTP %s', response.status_code)
        details = {}
        for item in response.json()['response'].get('store_items', []):
            option = item.get('best_purchase_option', {})
            ends = [discount['discount_end_date'] for discount in option.get('active_discounts') or [] if discount.get('discount_end_date')]
            details[f'{KINDS[item.get("item_type", 0)]}/{item["id"]}'] = {
                'ends_at': datetime.fromtimestamp(min(ends), UTC) if ends else None, 'package_id': option.get('packageid'),
                'has_purchases': WITH_PURCHASES in item.get('categories', {}).get('feature_categoryids', []),
            }
        return details

    # Корзина

    def get_cart(self) -> Cart:
        return self._ask_cart('GetCart', {}, is_change=False)

    def add_to_cart(self, package_ids: Iterable[int]) -> Cart:
        return self._ask_cart('AddItemsToCart', {'items': [{'packageid': package_id} for package_id in package_ids]}, is_change=True)

    def remove_from_cart(self, line_id: str) -> None:
        self._ask_cart('RemoveItemFromCart', {'line_item_id': line_id}, is_change=True)

    def _ask_cart(self, action: str, query: dict[str, Any], is_change: bool) -> Cart:
        url, token = f'{SteamUrl.API_URL}/IAccountCartService/{action}/v1/', {'access_token': self.session.access_token}
        body = {'input_json': json.dumps({'user_country': COUNTRY} | query)}
        response = self.session.http.post(url, params=token, data=body) if is_change else self.session.http.get(url, params=token | body)
        if not response.ok or response.headers.get('x-eresult') != '1':
            raise ApiException('Steam не пустил в корзину: HTTP %s, код %s', response.status_code, response.headers.get('x-eresult'))
        return Cart.model_validate(response.json()['response'].get('cart', {}))

    def get_owned_games(self) -> set[str]:
        """Игры, которые на аккаунте уже есть, вместе с бесплатными."""
        params = {
            'access_token': self.session.access_token, 'steamid': self.session.guard['steamid'], 'include_played_free_games': 1,
            'include_free_sub': 1,
        }
        response = self.session.http.get(f'{SteamUrl.API_URL}/IPlayerService/GetOwnedGames/v1/', params=params)
        if not response.ok:
            raise ApiException('Steam не отдал список твоих игр: HTTP %s', response.status_code)
        return {str(game['appid']) for game in response.json()['response'].get('games', [])}
