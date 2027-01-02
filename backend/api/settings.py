"""Настройки по частям: каждая страница кабинета знает только о своих. Все деньги в копейках."""

from typing import Annotated, Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field, NonNegativeInt, PositiveInt

from api.common import Farm, Trading
from bots.bargains import BargainBot
from bots.couriers import CourierBot
from bots.parser import ParserBot
from bots.seller import SellerBot
from core.language import Language
from core.logger import set_verbose
from schemas.settings import TradeSettings
from services.settings import SettingsService
from services.trading import TradingManager
from steam.models import GameOptions

AppId = Annotated[str, Field(pattern=r'^\d+$')]
Switch = Literal['selling', 'buying', 'parser', 'couriers', 'courier_buying', 'cards', 'bargains', 'bargain_buying']
# Кого перезапустить, чтобы заработали новые настройки. Закупка и карточки перечитывают свои сами
BOTS = {
    'selling': SellerBot.name, 'parser': ParserBot.name, 'couriers': CourierBot.name, 'courier_buying': CourierBot.name,
    'bargains': BargainBot.name, 'bargain_buying': BargainBot.name,
}

router = APIRouter()


class Selling(BaseModel):
    games: list[AppId]
    min_price: NonNegativeInt | None
    ignore_days: PositiveInt
    max_per_item: PositiveInt
    sell_every: PositiveInt


class Buying(BaseModel):
    everywhere: bool
    games: list[AppId]
    max_price: PositiveInt
    min_profit: PositiveInt
    max_unsold: PositiveInt


class Parser(BaseModel):
    everywhere: bool
    games: list[AppId]
    min_price: NonNegativeInt
    max_price: PositiveInt
    portion: PositiveInt


class Couriers(BaseModel):
    max_price: PositiveInt
    every: PositiveInt
    min_margin: PositiveInt
    per_day: PositiveInt


class Cards(BaseModel):
    keep_refunds: bool


class Bargains(BaseModel):
    max_price: PositiveInt
    min_profit: PositiveInt
    every: Annotated[int, Field(ge=6)]  # чаще незачем: полный проход без прокси длится часами
    week_limit: PositiveInt


class General(BaseModel):
    requests_per_minute: Annotated[int, Field(ge=1, le=20)]
    proxy_requests_per_minute: Annotated[int, Field(ge=1, le=30)]
    price_lifetime: PositiveInt
    inventory_lifetime: PositiveInt
    cancel_all_on_start: bool
    verbose_logs: bool


class LanguageChoice(BaseModel):
    language: Language


class SwitchChoice(BaseModel):
    is_on: bool


def pick(form: type[BaseModel], values: dict[str, Any]) -> dict[str, Any]:
    """Значения для формы. Не проверяем: пределы могли с тех пор стать строже, а показать сохранённое всё равно надо."""
    return {name: values[name] for name in form.model_fields}


def show(trade: TradeSettings) -> dict[str, Any]:
    seller, parser = trade.seller, trade.parser
    return {
        # Выключатели отдельно от остального: иначе старая вкладка, сохраняя предел цены, снова включила бы закупку
        'switches': {
            'selling': seller.is_on, 'buying': trade.buyer.is_on, 'parser': parser.is_on, 'couriers': parser.couriers,
            'courier_buying': parser.couriers_buy, 'cards': trade.cards.is_on, 'bargains': trade.bargains.is_on,
            'bargain_buying': trade.bargains.buy,
        },
        'selling': pick(Selling, seller.model_dump() | {'sell_every': trade.sell_every}),
        'buying': pick(Buying, trade.buyer.model_dump()),
        'parser': pick(Parser, parser.model_dump()),
        'couriers': {
            'max_price': parser.couriers_max_price, 'every': parser.couriers_every, 'min_margin': parser.couriers_min_margin,
            'per_day': parser.couriers_per_day,
        },
        'cards': pick(Cards, trade.cards.model_dump()),
        'bargains': pick(Bargains, trade.bargains.model_dump()),
        'general': pick(General, trade.model_dump()),
        'games': [{'app_id': game.app_id, 'title': game.title} for game in GameOptions.all()],
    }


def save(trade: TradeSettings, trading: TradingManager, part: str) -> dict[str, Any]:
    SettingsService().save_trade(trade)
    if part in BOTS:
        trading.apply_settings(BOTS[part])
    return show(trade)


@router.get('/settings')
def get_settings():
    return show(SettingsService().get_trade())


@router.put('/switches/{name}')
def switch(name: Switch, choice: SwitchChoice, trading: Trading, farm: Farm):
    """Включает или выключает одну часть бота."""
    trade = SettingsService().get_trade()
    part, field = {
        'selling': (trade.seller, 'is_on'), 'buying': (trade.buyer, 'is_on'), 'parser': (trade.parser, 'is_on'),
        'couriers': (trade.parser, 'couriers'), 'courier_buying': (trade.parser, 'couriers_buy'), 'cards': (trade.cards, 'is_on'),
        'bargains': (trade.bargains, 'is_on'), 'bargain_buying': (trade.bargains, 'buy'),
    }[name]
    setattr(part, field, choice.is_on)
    shown = save(trade, trading, name)
    farm.wake()
    return shown


@router.put('/settings/selling')
def save_selling(form: Selling, trading: Trading):
    trade = SettingsService().get_trade()
    trade.seller = trade.seller.model_copy(update=form.model_dump(exclude={'sell_every'}))
    trade.sell_every = form.sell_every
    return save(trade, trading, 'selling')


@router.put('/settings/buying')
def save_buying(form: Buying, trading: Trading):
    trade = SettingsService().get_trade()
    trade.buyer = trade.buyer.model_copy(update=form.model_dump())
    return save(trade, trading, 'buying')


@router.put('/settings/parser')
def save_parser(form: Parser, trading: Trading):
    trade = SettingsService().get_trade()
    trade.parser = trade.parser.model_copy(update=form.model_dump())
    return save(trade, trading, 'parser')


@router.put('/settings/couriers')
def save_couriers(form: Couriers, trading: Trading):
    trade = SettingsService().get_trade()
    trade.parser = trade.parser.model_copy(update={f'couriers_{name}': value for name, value in form.model_dump().items()})
    return save(trade, trading, 'couriers')


@router.put('/settings/cards')
def save_cards(form: Cards, trading: Trading, farm: Farm):
    trade = SettingsService().get_trade()
    trade.cards = trade.cards.model_copy(update=form.model_dump())
    shown = save(trade, trading, 'cards')
    farm.wake()
    return shown


@router.put('/settings/bargains')
def save_bargains(form: Bargains, trading: Trading):
    trade = SettingsService().get_trade()
    trade.bargains = trade.bargains.model_copy(update=form.model_dump())
    return save(trade, trading, 'bargains')


@router.put('/settings/general')
def save_general(form: General, trading: Trading):
    before = SettingsService().get_trade()
    trade = before.model_copy(update=form.model_dump())
    set_verbose(trade.verbose_logs)
    is_same = trade == before.model_copy(update={'verbose_logs': trade.verbose_logs})
    return save(trade, trading, '' if is_same else 'selling')  # подробность журнала действует сразу


@router.put('/language')
def save_language(choice: LanguageChoice):
    """Язык кабинета, журнала и сообщений в Telegram."""
    SettingsService().set_language(choice.language)
    return choice
