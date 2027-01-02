from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from http import HTTPStatus
from typing import TYPE_CHECKING, Any, TypeVar
from urllib.parse import quote

from steam.exceptions import ApiException, InvalidCredentials, ListChanged, TooManyRequests
from steam.models import GameOptions, SteamUrl
from steam.schemas import (
    BuyOrder,
    BuyOrderResult,
    Deal,
    FoundItem,
    InventoryItem,
    ItemPage,
    Lot,
    MarketLot,
    MarketLotsPage,
    OrderBook,
    PriceHistory,
    PurchaseResult,
    SearchPage,
    SellResult,
    Variant,
    parse_price,
)
from steam.utils import login_required

if TYPE_CHECKING:
    from requests import Response

    from steam.session import SteamSession

ACTIONS = '/market/actions'
MARKET_PAGE = f'{SteamUrl.COMMUNITY_URL}/market/'
PAGE_SIZE = 100
READ_ATTEMPTS = 4  # заявок и лотов много, и пока читаем список, что-нибудь могут купить
MAX_ORDERS = 1000  # больше за раз не читаем, это уже минута запросов. Те, что старше, проверяются по одной вместе с ценой
MANY_LOTS_FIRST = {'sort': 2, 'direction': 2}
EXPENSIVE_FIRST = {'sort': 3, 'direction': 2}
BY_NAME = {'sort': 1, 'direction': 1}  # единственный порядок, который не меняется, пока листаем
BILLING_FIELDS = (  # адрес нужен не всем странам, но пустые поля сайт шлёт всегда
    'first_name', 'last_name', 'billing_address', 'billing_address_two', 'billing_country', 'billing_city', 'billing_state',
    'billing_postal_code',
)
OK = 1
NOT_FOUND = 8
NOT_LOGGED_ON = 21
TOO_OFTEN = 84

Priced = TypeVar('Priced', OrderBook, PriceHistory, FoundItem, MarketLot)


class SteamMarket:
    """Маркет. Шлёт те же запросы, что и страницы сайта: чтение — queryAction, изменения — mutationAction."""

    LOT_CATEGORIES = ('active', 'pendingconfirmation', 'onhold')

    def __init__(self, session: SteamSession) -> None:
        self.session = session
        self.currency: int | None = None  # валюта кошелька, известна после входа
        self.can_hurry = True  # ставить и снимать заявки без долгих пауз, пока Steam не возразит

    # Цены

    def get_order_book(self, app_id: str, name: str) -> OrderBook | None:
        """Стакан предмета в валюте кошелька. None — Steam не знает такой предмет."""
        answer = self._query('/market/orderbook', 'Load', int(app_id), name)
        if not answer.get('success') or not answer.get('data'):
            return None
        return self._accept(OrderBook.model_validate(answer['data']))

    def get_lowest_price(self, app_id: str, name: str, currency: int) -> int:
        """Самый дешёвый лот в нужной валюте. Это старый запрос, но только он слушает, в какой валюте отвечать гостю."""
        params = {'country': 'RU', 'currency': currency, 'appid': app_id, 'market_hash_name': name}
        answer = self._read(self.session.http.get(f'{MARKET_PAGE}priceoverview/', params=params))
        price = parse_price((answer or {}).get('lowest_price') or '')
        if price is None:
            raise ApiException('Steam не назвал цену')
        return price

    def get_price_history(self, app_id: str, name: str) -> PriceHistory:
        """Продажи предмета за всё время: последний месяц по часам, раньше по дням."""
        return self._accept(PriceHistory.model_validate(self._query(ACTIONS, 'QueryPriceHistory', int(app_id), name)))

    def get_item(self, app_id: str, name: str) -> ItemPage:
        """Стакан, продажи и свои заявки со страницы предмета: один запрос вместо трёх."""
        if app_id == GameOptions.CS.app_id:  # там страница общая на все степени износа, а стакан на ней только один
            if (book := self.get_order_book(app_id, name)) is None:
                raise ApiException('Steam не знает такой предмет')
            return ItemPage(book=book, history=self.get_price_history(app_id, name))
        page = self._load_page(f'{MARKET_PAGE}listings/{app_id}/{quote(name, safe="")}')
        return ItemPage(
            book=self._accept(OrderBook.model_validate(self._find_query(page, 'market', 'orderbook', int(app_id), name))),
            history=self._accept(PriceHistory.model_validate(self._find_query(page, 'market', 'pricehistory', int(app_id), name))),
            my_orders=[BuyOrder.model_validate(order) for order in self._find_my_orders(page)],
        )

    def get_variants(self, app_id: str, page_name: str) -> list[Variant]:
        """Всё со страницы предмета одним запросом. У скинов CS она общая на все степени износа, StatTrak и сувениры."""
        page = self._load_page(f'{MARKET_PAGE}listings/{app_id}/{quote(page_name, safe="")}')
        looks, histories, books = (
            {key[-1]: data for key, data in self._find_queries(page, 'market', kind, int(app_id))}
            for kind in ('description', 'pricehistory', 'orderbook')
        )
        variants = [
            Variant(
                name=name, look=looks[name], history=self._accept(PriceHistory.model_validate(history)),
                book=self._accept(OrderBook.model_validate(books[name])) if name in books else None,
            )
            for name, history in histories.items() if name in looks
        ]
        if not variants:
            raise ApiException('Steam не прислал продажи предмета')
        return variants

    @login_required
    def buy_lot(self, listing_id: str, price: int, fee: int, confirmation_id: str = '0') -> PurchaseResult:
        """Покупает именно этот лот, деньги списываются сразу. Форма такая же, как у страницы предмета.

        Сбой сети не значит, что покупки не было: сначала нужно посмотреть в инвентарь.
        """
        form = {
            'sessionid': self.session.session_id,
            'currency': self.currency,
            'subtotal': price - fee,
            'fee': fee,
            'total': price,
            'tradefee_tax': 0,
            'quantity': 1,
            'confirmation': confirmation_id,
            'save_my_address': 0,
            **dict.fromkeys(BILLING_FIELDS, ''),
        }
        headers = {'Origin': SteamUrl.COMMUNITY_URL, 'Referer': MARKET_PAGE}
        fields = {name: (None, str(value)) for name, value in form.items()}
        response = self._post(f'{MARKET_PAGE}buylisting/{listing_id}', files=fields, headers=headers)
        answer = self._read(response)
        if not isinstance(answer, dict):
            raise ApiException('Steam непонятно ответил на покупку')
        return PurchaseResult.model_validate(answer | {'is_bought': response.ok})

    def _accept(self, priced: Priced) -> Priced:
        """Проверяет валюту цен: ошибки не будет, гостю Steam молча отвечает в другой."""
        if self.currency and priced.currency != self.currency:
            raise InvalidCredentials('Вход больше не действует: Steam отвечает как гостю')
        return priced

    # Поиск

    def search(
        self, app_id: str, start: int, filters: dict[str, list[str]], order: dict[str, int], max_price: int | None = None,
    ) -> SearchPage:
        """Предметы игры, у которых самый дешёвый лот стоит не дороже max_price. По 30 за раз."""
        query = {'appid': int(app_id), 'start': start, 'filters': filters, **order}
        if max_price:  # нижнюю границу Steam не соблюдает
            query['price'] = {'unMin': 0, 'unMax': max_price, 'eCurrency': self.currency}
        return SearchPage.model_validate(self._check(self._query(ACTIONS, 'Search', query)))

    def get_games(self) -> dict[str, str]:
        """Все игры, у которых есть предметы на маркете: номер -> название."""
        for line in self._load_page(f'{MARKET_PAGE}search').split('\n'):
            if '"participatingApps"' in line:
                return {app_id: game['name'] for app_id, game in json.loads(line)['participatingApps'].items()}
        raise ApiException('Steam не прислал список игр маркета')

    def get_market_lots(self, app_id: str, name: str, start: int, max_price: int) -> MarketLotsPage:
        """Лоты предмета по одному не дороже max_price, сначала дешёвые, по 20 за раз."""
        query = {
            'appid': int(app_id),
            'strItemName': name,
            'start': start,
            'filters': {},
            'accessoryFilters': {},
            'propertyFilters': {},
            'price': {'unMin': 0, 'unMax': max_price, 'eCurrency': self.currency},
        }
        page = MarketLotsPage.model_validate(self._check(self._query(ACTIONS, 'QueryListingsForItem', query)))
        for lot in page.lots:
            self._accept(lot)
        return page

    # Свои лоты

    @login_required
    def get_my_lots(self) -> list[Lot]:
        lots = {}
        for category in self.LOT_CATEGORIES:
            rows = self._load_all('QueryMyListings', {'category': category, 'bGetAllData': True})
            lots |= {lot.listing_id: lot for lot in map(Lot.model_validate, rows)}
        return list(lots.values())

    @login_required
    def sell(self, item: InventoryItem, seller_price: int) -> SellResult:
        """Выставляет предмет. seller_price — сколько получим мы, без комиссий.

        Сбой сети не значит, что лот не появился: перед повтором нужно перечитать свои лоты.
        """
        form = {
            'sessionid': self.session.session_id,
            'appid': item.app_id,
            'contextid': item.context_id,
            'assetid': item.asset_id,
            'amount': item.amount,
            'price': seller_price,
        }
        headers = {'Referer': f'{SteamUrl.COMMUNITY_URL}/profiles/{self.session.guard["steamid"]}/inventory'}
        url = f'{SteamUrl.COMMUNITY_URL}/market/sellitem/'
        answer = self._read(self._post(url, data=form, headers=headers))
        if not isinstance(answer, dict) or 'success' not in answer:
            raise ApiException('Steam непонятно ответил на продажу')
        return SellResult.model_validate(answer)

    @login_required
    def cancel_lot(self, listing_id: str) -> None:
        if (code := self._change('CancelSellListing', listing_id)) != OK:
            raise ApiException('Steam не снял лот %s, код %s', listing_id, code)

    # История

    @login_required
    def get_deals(self, page: int) -> list[Deal] | None:
        """Продажи и покупки, новые сверху, до 50 на странице. None — страницы кончились."""
        response = self._request_page(f'{MARKET_PAGE}history', p=page)
        if response.is_redirect and '/market/history' in response.headers['Location']:  # страниц меньше: Steam возвращает на последнюю
            return None
        rows = self._check(self._find_query(self._read_page(response), 'history'))['rgItems']
        if not rows:
            return None
        return [Deal.model_validate(row) for row in rows if row['event_type'] in (Deal.SALE, Deal.PURCHASE)]

    # Свои заявки на покупку

    @login_required
    def get_my_orders(self) -> tuple[list[BuyOrder], bool]:
        """Стоящие заявки, новые сверху. Второе значение — все ли они здесь."""
        rows, total = self._load_rows('QueryMyBuyOrders', True, MAX_ORDERS)
        return [BuyOrder.model_validate(row['order']) for row in rows], len(rows) == total < MAX_ORDERS

    @login_required
    def is_order_standing(self, order_id: str) -> bool:
        answer = self._query(ACTIONS, 'QueryBuyOrderStatus', order_id)
        if answer.get('eResult') == NOT_FOUND:  # сняли или уже исполнили
            return False
        return self._check(answer)['active']

    @login_required
    def create_order(self, app_id: str, name: str, price: int, confirmation_id: str | None = None) -> BuyOrderResult:
        """Заявка на покупку одной штуки. Цена — сколько заплатим, в копейках.

        Сбой сети не значит, что заявки нет: перед повтором нужно перечитать свои заявки.
        """
        order = {
            'appid': int(app_id),
            'market_hash_name': name,
            'eCurrency': self.currency,
            'price_total': price,
            'quantity': 1,
            'tradefee_tax': 0,
            'bSaveAddress': False,
        }
        if confirmation_id:
            order['confirmation_id'] = confirmation_id
        with self._hurry() as is_quick:
            result = BuyOrderResult.model_validate(self._change('CreateBuyOrder', order, is_quick=is_quick))
            self._raise_for_code(result.code)
        return result

    @login_required
    def cancel_order(self, order_id: str) -> None:
        with self._hurry() as is_quick:
            code = self._change('CancelBuyOrder', order_id, is_quick=is_quick)
            self._raise_for_code(code)
        if code != OK:
            raise ApiException('Steam не снял заявку %s, код %s', order_id, code)

    @contextmanager
    def _hurry(self) -> Iterator[bool]:
        """Заявки Steam разрешает ставить и снимать намного чаще, чем спрашивать цены. Возразит хоть раз — дальше ждём, как со всем остальным."""
        try:
            yield self.can_hurry
        except TooManyRequests:
            self.can_hurry = False
            raise

    # Общее

    def _query(self, path: str, action: str, *args: Any) -> Any:
        params = {'q': action, 'qp': json.dumps(args, ensure_ascii=False, separators=(',', ':'))}
        headers = {'x-valve-request-type': 'queryAction'}
        url = f'{SteamUrl.COMMUNITY_URL}{path}'

        response = self.session.http.get(url, params=params, headers=headers, allow_redirects=False)
        if self._is_sent_to_check(response):
            response = self.session.http.get(url, params=params, headers=headers, allow_redirects=False)
        return self._get_data(response)

    def _change(self, action: str, *args: Any, is_quick: bool = False) -> Any:
        body = json.dumps({'m': action, 'mp': args}, ensure_ascii=False, separators=(',', ':')).encode()
        headers = {
            'x-valve-request-type': 'mutationAction',
            'Content-Type': 'application/json; charset=utf-8',
            'Origin': SteamUrl.COMMUNITY_URL,
            'Referer': MARKET_PAGE,
        }
        url = f'{SteamUrl.COMMUNITY_URL}{ACTIONS}'
        return self._get_data(self._post(url, data=body, headers=headers, is_quick=is_quick))

    def _post(self, url: str, **kwargs: Any) -> Response:
        response = self.session.http.post(url, allow_redirects=False, **kwargs)
        if self._is_sent_to_check(response):
            raise ApiException('Steam перепроверил доступ к маркету, запрос нужно повторить')
        return response

    def _is_sent_to_check(self, response: Response) -> bool:
        """Время от времени Steam проверяет, можно ли аккаунту на маркет. Достаточно открыть страницу маркета."""
        if not response.is_redirect or 'eligibilitycheck' not in response.headers.get('Location', ''):
            return False
        self.session.http.get(MARKET_PAGE)
        return True

    def _load_all(self, action: str, option: Any) -> list[dict]:
        """Все строки списка. Неполный список считаем ошибкой: по нему бот решает, что уже выставлено."""
        rows, total = self._load_rows(action, option)
        if len(rows) < total:
            raise ApiException('Steam отдал не всё: %s из %s (%s)', len(rows), total, action)
        return rows

    def _load_rows(self, action: str, option: Any, most: int | None = None) -> tuple[list[dict], int]:
        """Первые строки списка, не больше most, и сколько их у Steam всего. Если список сдвинулся, пока его читали, читаем заново."""
        for _ in range(READ_ATTEMPTS - 1):
            with suppress(ListChanged):
                return self._read_rows(action, option, most)
        return self._read_rows(action, option, most)

    def _read_rows(self, action: str, option: Any, most: int | None) -> tuple[list[dict], int]:
        rows: list[dict] = []
        total = None
        while True:
            page = self._check(self._query(ACTIONS, action, len(rows), PAGE_SIZE, option))
            if rows and page['cTotal'] != total:  # лот купили, строки сдвинулись, и одну мы могли пропустить
                raise ListChanged('Список изменился, пока его читали (%s)', action)
            total = page['cTotal']
            rows += page['rgItems']
            if not page['rgItems'] or len(rows) >= min(total, most or total):
                return rows, total

    def _get_data(self, response: Response) -> Any:
        answer = self._read(response)
        code = answer.get('success') if isinstance(answer, dict) else None
        self._raise_for_code(code)
        if not response.ok or not isinstance(answer, dict) or answer.get('data') is None:
            raise ApiException('Steam отклонил запрос: HTTP %s, код %s', response.status_code, code)
        return answer['data']

    def _raise_for_code(self, code: Any) -> None:
        if code == TOO_OFTEN:
            self.session.http.limiter.punish()
            raise TooManyRequests('Steam просит подождать (код 84)')
        if code == NOT_LOGGED_ON:
            raise InvalidCredentials('Вход больше не действует')

    def _check(self, page: dict) -> dict:
        code = page.get('eResult')
        self._raise_for_code(code)
        if code != OK:
            raise ApiException('Steam ответил кодом %s', code)
        return page

    def _load_page(self, url: str) -> str:
        """Страница сайта без вёрстки: только данные, которые на ней показаны."""
        return self._read_page(self._request_page(url))

    def _request_page(self, url: str, **params: Any) -> Response:
        headers = {'x-valve-request-type': 'routeData'}
        response = self.session.http.get(url, params=params, headers=headers, allow_redirects=False)
        if self._is_sent_to_check(response):
            response = self.session.http.get(url, params=params, headers=headers, allow_redirects=False)
        return response

    def _read_page(self, response: Response) -> str:
        if response.is_redirect and '/login' not in response.headers['Location']:
            raise ApiException('Steam перевёл на другую страницу')
        self._check_status(response)
        if not response.ok:
            raise ApiException('Steam не отдал страницу: HTTP %s', response.status_code)
        return response.text

    def _find_query(self, page: str, *key: Any) -> dict:
        for _, data in self._find_queries(page, *key):
            return data
        raise ApiException('Steam не прислал данные страницы (%s)', key[-1])

    @staticmethod
    def _find_queries(page: str, *key: Any) -> Iterator[tuple[list, dict]]:
        """Данные страницы Steam шлёт построчно, в одной из строк лежат ответы на её запросы. key — начало ключа запроса."""
        for line in page.split('\n'):
            if '"queryData"' not in line:
                continue
            for query in json.loads(json.loads(line)['queryData'])['queries']:
                if tuple(query['queryKey'][:len(key)]) == key and query['state'].get('data'):
                    yield query['queryKey'], query['state']['data']

    @staticmethod
    def _find_my_orders(page: str) -> list[dict]:
        for line in page.split('\n'):
            if '"myOrders"' in line and (orders := json.loads(line).get('myOrders')):
                return orders['rgBuyOrders']
        return []

    @staticmethod
    def _check_status(response: Response) -> None:
        if response.is_redirect or response.status_code == HTTPStatus.UNAUTHORIZED:
            raise InvalidCredentials('Вход больше не действует')

    def _read(self, response: Response) -> Any:
        self._check_status(response)
        try:
            return response.json()
        except ValueError:
            raise ApiException('Steam ответил не по форме: HTTP %s', response.status_code) from None
