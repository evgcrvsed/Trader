"""Настройки торговли. Цены в копейках."""

from pydantic import BaseModel, NonNegativeInt, PositiveInt

from steam.models import GameOptions


class SellerSettings(BaseModel):
    is_on: bool = True
    games: list[str] = [
        game.app_id for game in (
            GameOptions.STEAM, GameOptions.TF2, GameOptions.DOTA2, GameOptions.DST, GameOptions.RUST, GameOptions.SBOX,
        )
    ]
    min_price: NonNegativeInt | None = None  # None — минимум, который сейчас разрешает Steam
    ignore_days: PositiveInt = 7
    max_per_item: PositiveInt = 2


class BuyerSettings(BaseModel):
    is_on: bool = False  # тратить деньги бот начинает, только когда владелец сам это включит
    everywhere: bool = False  # во всех играх, цены которых знает парсер, а не только в games
    games: list[str] = [GameOptions.TF2.app_id]
    max_price: PositiveInt = 50_000
    min_profit: PositiveInt = 200  # проверено на прошлом: весь навар меньше 2 ₽ — это пятая часть заявок и 2% заработка
    max_unsold: PositiveInt = 250_000  # столько денег может лежать в купленном, но ещё не проданном


class ParserSettings(BaseModel):
    is_on: bool = False
    everywhere: bool = False  # собирать все игры маркета, в том числе новые, а не только games
    games: list[str] = [
        game.app_id for game in (GameOptions.DST, GameOptions.TF2, GameOptions.RUST, GameOptions.CS, GameOptions.DOTA2)
    ]
    min_price: NonNegativeInt = 1_000  # на том, что дешевле, навар копеечный
    max_price: PositiveInt = 200_000
    portion: PositiveInt = 300  # столько предметов пробуем в каждой игре, а потом идём туда, где выгодное попадалось чаще
    couriers: bool = False  # искать в Dota 2 курьеров с дорогими гемами
    couriers_max_price: PositiveInt = 300_000
    couriers_every: PositiveInt = 10  # минут
    couriers_buy: bool = False  # тратить деньги бот начинает, только когда владелец сам это включит
    couriers_min_margin: PositiveInt = 20  # %
    couriers_per_day: PositiveInt = 1


class BargainSettings(BaseModel):
    """Какие игры со скидкой окупятся карточками."""

    is_on: bool = False
    max_price: PositiveInt = 10_000  # дороже карточками почти не окупаются
    min_profit: PositiveInt = 1000
    every: PositiveInt = 24  # часов: цены карточек за день меняются мало
    buy: bool = False  # тратить деньги бот начинает, только когда владелец сам это включит
    week_limit: PositiveInt = 30_000  # больше этого за неделю сам не потратит


class CardSettings(BaseModel):
    is_on: bool = False
    keep_refunds: bool = True  # не накручивать часы в играх, за которые ещё можно вернуть деньги


class TradeSettings(BaseModel):
    cancel_all_on_start: bool = False
    requests_per_minute: PositiveInt = 14
    proxy_requests_per_minute: PositiveInt = 18  # с каждого прокси. Страниц всё равно берём меньше, см. steam/readers.py
    sell_every: PositiveInt = 30  # минут между кругами продажи, пока работает парсер
    price_lifetime: PositiveInt = 30  # минут
    inventory_lifetime: PositiveInt = 60  # минут
    verbose_logs: bool = False
    seller: SellerSettings = SellerSettings()
    buyer: BuyerSettings = BuyerSettings()
    parser: ParserSettings = ParserSettings()
    cards: CardSettings = CardSettings()
    bargains: BargainSettings = BargainSettings()
