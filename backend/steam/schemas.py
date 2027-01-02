"""Проверенные ответы Steam: боты работают с ними, а не с сырыми словарями."""

from __future__ import annotations

import html
import re
from collections import Counter
from collections.abc import Iterable
from datetime import datetime
from itertools import batched
from typing import Any, ClassVar, Self

from pydantic import (
    AliasChoices,
    AliasPath,
    BaseModel,
    ConfigDict,
    Field,
    ValidationInfo,
    field_validator,
    model_validator,
)

NO_ORDERS = 0
NO_SELLERS = 9_999_999


class SteamSchema(BaseModel):
    model_config = ConfigDict(
        frozen=True, coerce_numbers_to_str=True, validate_by_name=True, validate_by_alias=True,
    )


class WalletInfo(SteamSchema):
    """Комиссии маркета и баланс из g_rgWalletInfo, суммы в копейках."""

    currency: int = Field(validation_alias='wallet_currency')
    balance: int = Field(0, validation_alias='wallet_balance')
    fee_percent: float = Field(0.05, validation_alias='wallet_fee_percent')
    market_minimum: int = Field(1, validation_alias='wallet_market_minimum')
    currency_increment: int = Field(1, validation_alias='wallet_currency_increment')
    publisher_fee_percent: float = Field(0.10, validation_alias='wallet_publisher_fee_percent_default')

    @property
    def lowest_price(self) -> int:
        """Самая низкая цена лота, какую разрешает Steam: минимум продавцу и столько же каждой из двух комиссий."""
        return 3 * self.market_minimum


# Сверено с точными ценами своих заявок и лотов. После пересчёта цена расходится с настоящей на цент-два чужой валюты,
# причём заявка всегда выходит дешевле. Мелкие деньги вроде тенге Steam и сам округляет, там погрешность в копейках
CENTS_OFF = 2.5
LEAST_ERROR = 40  # копеек
NEAR_CENTS = 2  # заявки ближе друг к другу через чужую валюту не различить
RATE_DRIFT = 0.005


class OrderBook(SteamSchema):
    """Стакан предмета: лучшая заявка на покупку и самый дешёвый лот. Цены — что платит покупатель, в копейках."""

    buy_order: int = Field(NO_ORDERS, validation_alias='amtMaxBuyOrder')
    sell_order: int = Field(NO_SELLERS, validation_alias='amtMinSellOrder')
    currency: int = Field(validation_alias='eCurrency')
    orders_count: int = Field(0, validation_alias='cBuyOrders')
    sellers_count: int = Field(0, validation_alias='cSellOrders')
    is_rough: bool = False  # переведена из чужой валюты: для поиска годится, а торговать по ней нельзя
    # На сколько копеек пересчитанные цены могут отличаться от настоящих: заявка вниз и вверх, лот в обе стороны
    order_error: int = Field(0, exclude=True)
    order_excess: int = Field(0, exclude=True)
    lot_error: int = Field(0, exclude=True)
    near: int = Field(0, exclude=True)  # заявки, между которыми меньше стольких копеек, не различить
    near_count: int = Field(0, exclude=True)  # сколько их рядом с лучшей, вместе с ней
    # Начала обеих очередей: цена, сколько по ней лотов или заявок, следующая цена… В базе не хранятся
    sell_levels: list[int] = Field([], validation_alias='rgCompactSellOrders', exclude=True)
    buy_levels: list[int] = Field([], validation_alias='rgCompactBuyOrders', exclude=True)

    @field_validator('buy_order', 'sell_order', 'sell_levels', 'buy_levels', mode='before')
    @classmethod
    def empty_means_nobody(cls, value: Any, info: ValidationInfo) -> Any:
        return value or cls.model_fields[info.field_name].default

    @property
    def has_sellers(self) -> bool:
        return self.sell_order != NO_SELLERS

    def exchange(self, rate: float, currency: int) -> Self:
        """Тот же стакан в другой валюте. Очереди не переводим: нужны они только своим лотам и заявкам."""
        sell_order = round(self.sell_order * rate) if self.has_sellers else NO_SELLERS
        error, near = max(LEAST_ERROR, round(rate * CENTS_OFF)), max(NEAR_CENTS, LEAST_ERROR / rate if rate < 1 else 0)
        return self.model_copy(update={
            'buy_order': round(self.buy_order * rate), 'sell_order': sell_order, 'currency': currency, 'is_rough': True,
            'sell_levels': [], 'buy_levels': [], 'order_error': error, 'lot_error': error,
            'order_excess': LEAST_ERROR if rate < 1 else round(rate / 10), 'near': round((near + 1) * rate),
            'near_count': sum(count for price, count in batched(self.buy_levels, 2) if price >= self.buy_order - near),
        })

    def confirm(self, lot: int) -> Self | None:
        """Пересчитанный стакан, по которому уже можно ставить новую заявку. lot — самый дешёвый лот точно, в нашей валюте.

        Сошёлся лот — значит, верен и курс. А лучшая заявка на самом деле бывает чуть дороже пересчитанной, поэтому берём её с запасом.
        None — лот не сошёлся.
        """
        if not self.is_lot_at(lot):
            return None
        return self.model_copy(update={
            'buy_order': self.buy_order + self.order_error, 'sell_order': lot, 'is_rough': False, 'order_error': 0, 'lot_error': 0,
        })

    def is_order_at(self, price: int) -> bool:
        """Стоит ли лучшая заявка по этой цене, если не считать погрешности пересчёта."""
        return -self.order_error - price * RATE_DRIFT <= self.buy_order - price <= self.order_excess

    def is_lot_at(self, price: int) -> bool:
        """То же о самом дешёвом лоте."""
        return abs(self.sell_order - price) <= self.lot_error + price * RATE_DRIFT

    def get_cheapest_foreign(self, my_prices: Iterable[int]) -> int:
        """Самый дешёвый чужой лот: свои из очереди вычитаем."""
        mine = Counter(my_prices)
        return next((price for price, count in batched(self.sell_levels, 2) if count > mine[price]), NO_SELLERS)

    def without_my_order(self, my_price: int) -> Self:
        """Стакан, в котором лучшая заявка — чужая."""
        foreign = next((price for price, count in batched(self.buy_levels, 2) if price != my_price or count > 1), NO_ORDERS)
        return self.model_copy(update={'buy_order': foreign})


class ItemLook(SteamSchema):
    """Как предмет выглядит. Нужно только кабинету, на торговлю не влияет."""

    title: str = Field('', validation_alias=AliasChoices('market_name', 'name'))
    kind: str = Field('', validation_alias='type')
    details: str = Field('', validation_alias='descriptions')
    icon: str = Field('', validation_alias='icon_url')

    @field_validator('title', 'kind', 'icon', mode='before')
    @classmethod
    def empty_text(cls, value: Any) -> Any:
        return value or ''

    @field_validator('details', mode='before')
    @classmethod
    def join_lines(cls, value: Any) -> Any:
        if not isinstance(value, list):
            return value or ''
        lines = (html.unescape(re.sub(r'<[^>]+>|\[/?\w+[^\]]*\]', ' ', line.get('value') or '')).strip() for line in value)
        return '\n'.join(filter(None, lines))


def per_unit(*names: str) -> AliasChoices:
    return AliasChoices(*(AliasPath('listing', name) for name in names))


class Lot(SteamSchema):
    """Свой лот на маркете."""

    WAITING: ClassVar = 17  # ждёт подтверждения в Steam Guard

    listing_id: str = Field(validation_alias=AliasPath('listing', 'listingid'))
    status: int = Field(0, validation_alias=AliasPath('listing', 'status'))
    seller_price: int = Field(validation_alias=per_unit('original_price_per_unit', 'price'))
    steam_fee: int = Field(validation_alias=per_unit('steam_fee_per_unit', 'steam_fee'))
    publisher_fee: int = Field(validation_alias=per_unit('publisher_fee_per_unit', 'publisher_fee'))
    app_id: str = Field(validation_alias=AliasPath('description', 'appid'))
    name: str = Field(validation_alias=AliasPath('description', 'market_hash_name'))
    look: ItemLook = Field(validation_alias='description')
    listed_at: datetime = Field(validation_alias=AliasPath('listing', 'time_created'))
    market_low: int | None = None
    market_low_currency: int | None = Field(None, validation_alias='recent_price_currency')

    @property
    def price(self) -> int:
        """Сколько заплатит покупатель."""
        return self.seller_price + self.steam_fee + self.publisher_fee

    @property
    def is_waiting(self) -> bool:
        return self.status == self.WAITING


class Deal(SteamSchema):
    """Продажа или покупка из истории маркета."""

    SALE: ClassVar = 3
    PURCHASE: ClassVar = 4

    listing_id: str = Field(validation_alias=AliasPath('listing', 'listingid'))
    event: int = Field(validation_alias='event_type')
    app_id: str = Field(validation_alias=AliasPath('description', 'appid'))
    name: str = Field(validation_alias=AliasPath('description', 'market_hash_name'))
    context_id: str = Field('', validation_alias=AliasPath('listing', 'asset', 'contextid'))
    hold_days: int | None = Field(None, validation_alias=AliasPath('description', 'market_marketable_restriction'))
    look: ItemLook = Field(validation_alias='description')
    received: int = Field(0, validation_alias=AliasPath('purchase', 'received_amount'))
    paid: int = Field(0, validation_alias=AliasPath('purchase', 'paid_amount'))
    paid_fee: int = Field(0, validation_alias=AliasPath('purchase', 'paid_fee'))
    made_at: datetime = Field(validation_alias='time_event')

    @property
    def is_sale(self) -> bool:
        return self.event == self.SALE

    @property
    def money(self) -> int:
        """Сколько получили или сколько заплатили вместе с комиссией."""
        return self.received if self.is_sale else self.paid + self.paid_fee


class BuyOrder(SteamSchema):
    """Своя заявка на покупку."""

    order_id: str = Field(validation_alias='buy_orderid')
    price: int
    app_id: str = Field(validation_alias='appid')
    name: str = Field(validation_alias='hash_name')


class ItemPage(SteamSchema):
    """Что бот узнаёт о предмете за один запрос."""

    book: OrderBook
    history: PriceHistory
    my_orders: list[BuyOrder] = []  # свои заявки на него. Для CS Steam их так не отдаёт


class CardDrops(SteamSchema):
    """Строка страницы значков: сколько карточек ещё выпадет в игре."""

    app_id: str
    name: str
    drops_left: int
    hours: float


class InventoryItem(SteamSchema):
    asset_id: str = Field(validation_alias='id')
    app_id: str = Field(validation_alias='appid')
    context_id: str = Field(validation_alias='contextid')
    name: str = Field(validation_alias='market_hash_name')
    marketable: bool
    amount: int
    sealed_type: int | None = None
    look: ItemLook

    @model_validator(mode='before')
    @classmethod
    def take_look(cls, data: Any) -> Any:
        return {**data, 'look': data} if isinstance(data, dict) and 'look' not in data else data

    @property
    def can_be_sold(self) -> bool:
        return self.marketable and self.sealed_type != 1  # 1 — уже выставлен, но ещё лежит в инвентаре


def parse_price(text: str) -> int | None:
    """«RUB 27.02», «0,23 $» или «2 683,12 руб.» -> копейки. У валют без мелочи вроде тенге дробной части нет. None — цены в тексте нет."""
    found = re.search(r'\d[\d\s.,]*', text)
    if not found:
        return None
    number = found.group().strip(' \xa0.,')
    has_cents = re.search(r'[.,]\d\d$', number)
    return int(re.sub(r'\D', '', number)) * (1 if has_cents else 100)


class FoundItem(SteamSchema):
    """Строка поиска по маркету."""

    WEARS: ClassVar = ('(Factory New)', '(Minimal Wear)', '(Field-Tested)', '(Well-Worn)', '(Battle-Scarred)')

    name: str = Field(validation_alias=AliasPath('asset_description', 'market_hash_name'))
    look: ItemLook = Field(validation_alias='asset_description')
    game: str = Field('', validation_alias=AliasPath('app', 'strName'))
    # В CS у предмета своё имя страницы, а скин там один на все степени износа
    group: str | None = Field(None, validation_alias=AliasPath('asset_description', 'market_bucket_group_id'))
    lots: int = Field(0, validation_alias='cSellOrders')
    price_text: str | None = Field(None, validation_alias='strMinSellSubtotal')
    currency: int | None = Field(None, validation_alias='eCurrency')

    @field_validator('game')
    @classmethod
    def read_signs(cls, value: str) -> str:
        """«s&amp;box» -> «s&box»."""
        return html.unescape(value)

    @property
    def has_wear(self) -> bool:
        """Скин CS: в строке поиска все его степени износа сразу."""
        return bool(self.group) and self.name.endswith(self.WEARS)

    def get_price(self, currency: int) -> int | None:
        """Цена самого дешёвого лота. None — Steam назвал её не в той валюте: у разных игр она разная."""
        return parse_price(self.price_text or '') if self.currency == currency else None

    def exchange(self, rate: float, currency: int) -> Self:
        price = parse_price(self.price_text or '')
        text = None if price is None else f'{(price - 0.5) * rate / 100:.2f}'  # цента до целого не хватало: у дешёвых это заметно
        return self.model_copy(update={'price_text': text, 'currency': currency})


class SearchPage(SteamSchema):
    total: int = Field(validation_alias='total_count')
    items: list[FoundItem] = Field(validation_alias='results')

    @property
    def game(self) -> str:
        return self.items[0].game if self.items else ''


class Offer(SteamSchema):
    """Игра или набор игр из списка скидок магазина."""

    id: str  # как в адресе магазина: app/357070 или sub/66335
    name: str
    image: str = ''
    price: int
    discount: int = 0
    app_ids: list[str]
    ends_at: datetime | None = None  # до какого времени скидка
    package_id: int | None = None  # по этому номеру её кладут в корзину


class CartLine(SteamSchema):
    id: str = Field(validation_alias='line_item_id')
    package_id: int | None = Field(None, validation_alias='packageid')  # None — набор из нескольких пакетов
    is_gift: bool = Field(False, validation_alias=AliasPath('flags', 'is_gift'))
    is_private: bool = Field(False, validation_alias=AliasPath('flags', 'is_private'))  # друзья о такой покупке не узнают

    @property
    def is_simple(self) -> bool:
        """Такую строку можно убрать из корзины и потом вернуть точно такой же."""
        return self.package_id is not None and not self.is_gift and not self.is_private


class Cart(SteamSchema):
    """Корзина аккаунта в магазине."""

    lines: list[CartLine] = Field([], validation_alias='line_items')

    @property
    def package_ids(self) -> set[int | None]:
        return {line.package_id for line in self.lines}


class OffersPage(SteamSchema):
    total: int
    offers: list[Offer]


class MarketLot(SteamSchema):
    """Чужой лот. У курьеров и скинов важен сам экземпляр: какие в нём гемы."""

    GEM: ClassVar = re.compile(r'>([^<>]+)</span><br><span[^>]*>(Prismatic|Ethereal) Gem</span>')

    listing_id: str = Field(validation_alias='listingid')
    seller_price: int = Field(validation_alias='unPricePerUnit')
    fee: int = Field(validation_alias='unFeePerUnit')
    currency: int = Field(validation_alias='eCurrency')
    gems: list[str] = Field(validation_alias=AliasPath('description', 'descriptions'))

    @field_validator('gems', mode='before')
    @classmethod
    def find_gems(cls, value: Any) -> Any:
        """Названия — как у самих гемов на маркете: «Prismatic: Dredge Earth»."""
        text = ''.join(line.get('value') or '' for line in value or [])
        return [f'{kind}: {html.unescape(name)}' for name, kind in cls.GEM.findall(text)]

    @property
    def price(self) -> int:
        """Сколько заплатит покупатель."""
        return self.seller_price + self.fee


class MarketLotsPage(SteamSchema):
    total: int = Field(validation_alias='total_count')
    lots: list[MarketLot] = Field(validation_alias='listings')


class SalePoint(SteamSchema):
    """Продажи за час или за день."""

    time: datetime
    price: int = Field(validation_alias='price_median')  # Steam отдаёт рубли, храним копейки
    count: int = Field(validation_alias='purchases')

    @field_validator('price', mode='before')
    @classmethod
    def to_kopecks(cls, value: Any) -> int:
        return round(float(value) * 100)


class PriceHistory(SteamSchema):
    currency: int = Field(validation_alias='ecurrency')
    points: list[SalePoint] = Field(validation_alias='prices')

    @field_validator('points', mode='before')
    @classmethod
    def empty_means_no_sales(cls, value: Any) -> Any:
        return value or []

    def exchange(self, rate: float, currency: int) -> Self:
        points = [point.model_copy(update={'price': round(point.price * rate)}) for point in self.points]
        return self.model_copy(update={'points': points, 'currency': currency})


class Variant(SteamSchema):
    """Предмет с его страницы. У скина CS на одной странице несколько таких, и стакан есть только у одного."""

    name: str
    look: ItemLook
    history: PriceHistory | None = None  # None — не узнавали: судя по стакану, на предмете не заработать
    book: OrderBook | None = None


class SellResult(SteamSchema):
    success: bool = False
    listing_id: str | None = Field(None, validation_alias='listingid')
    needs_confirmation: bool = Field(False, validation_alias='requires_confirmation')
    message: str | None = None


class PurchaseResult(SteamSchema):
    is_bought: bool = False
    confirmation_id: str | None = Field(None, validation_alias=AliasPath('confirmation', 'confirmation_id'))
    message: str | None = None


class BuyOrderResult(SteamSchema):
    OK: ClassVar = 1
    NEEDS_CONFIRMATION: ClassVar = 22
    LIMIT_EXCEEDED: ClassVar = 25
    ALREADY_ORDERED: ClassVar = (29, 30)
    # Дело во всём аккаунте: новое устройство, закрыт доступ к маркету, полон инвентарь. Сайт объясняет каждый такой отказ
    ACCOUNT_TROUBLE: ClassVar = (11, 15, 24, 57, 65, 72, 80, 82, 83)

    code: int = Field(validation_alias='eResult')
    order_id: str | None = Field(None, validation_alias='buy_orderid')
    confirmation_id: str | None = None
    limit: int | None = Field(None, validation_alias=AliasPath('limits', 'amtLimit'))  # предел для суммы всех заявок
    outstanding: int = Field(0, validation_alias=AliasPath('limits', 'amtOutstanding'))  # и на сколько их уже стоит
