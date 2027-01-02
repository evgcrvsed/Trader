from __future__ import annotations

from enum import IntEnum
from typing import NamedTuple

from core.language import tr


class Game(NamedTuple):
    app_id: str
    context_id: str
    title: str


COMMON_CONTEXT = '2'  # почти у всех игр инвентарь один, под этим номером


class GameOptions:
    STEAM = Game('753', '6', 'Steam')
    DOTA2 = Game('570', '2', 'Dota 2')
    CS = Game('730', '2', 'CS2')
    TF2 = Game('440', '2', 'TF2')
    PUBG = Game('578080', '2', 'PUBG')
    RUST = Game('252490', '2', 'Rust')
    DST = Game('322330', '1', "Don't Starve Together")
    SBOX = Game('590830', '2', 's&box')
    UNTURNED = Game('304930', '2', 'Unturned')

    @classmethod
    def get_hold_days(cls, app_id: str) -> int:
        """Через сколько дней купленное на маркете можно продать там же."""
        return 0 if app_id == cls.TF2.app_id else 7

    @classmethod
    def all(cls) -> list[Game]:
        return [game for game in vars(cls).values() if isinstance(game, Game)]

    @classmethod
    def by_app_id(cls, app_id: str) -> Game:
        for game in cls.all():
            if game.app_id == app_id:
                return game
        raise ValueError(tr('Неизвестная игра %s: добавь её в GameOptions (steam/models.py)', app_id))


class Asset:
    def __init__(self, asset_id: str, game: Game, amount: int = 1) -> None:
        self.asset_id = asset_id
        self.game = game
        self.amount = amount

    def to_dict(self) -> dict:
        return {
            'appid': int(self.game.app_id),
            'contextid': self.game.context_id,
            'amount': self.amount,
            'assetid': self.asset_id,
        }


class Currency(IntEnum):
    USD = 1
    GBP = 2
    EURO = 3
    CHF = 4
    RUB = 5
    PLN = 6
    BRL = 7
    JPY = 8
    NOK = 9
    IDR = 10
    MYR = 11
    PHP = 12
    SGD = 13
    THB = 14
    VND = 15
    KRW = 16
    TRY = 17
    UAH = 18
    MXN = 19
    CAD = 20
    AUD = 21
    NZD = 22
    CNY = 23
    INR = 24
    CLP = 25
    PEN = 26
    COP = 27
    ZAR = 28
    HKD = 29
    TWD = 30
    SAR = 31
    AED = 32
    SEK = 33
    ARS = 34
    ILS = 35
    BYN = 36
    KZT = 37
    KWD = 38
    QAR = 39
    CRC = 40
    UYU = 41
    BGN = 42
    HRK = 43
    CZK = 44
    DKK = 45
    HUF = 46
    RON = 47


class TradeOfferState(IntEnum):
    Invalid = 1
    Active = 2
    Accepted = 3
    Countered = 4
    Expired = 5
    Canceled = 6
    Declined = 7
    InvalidItems = 8
    ConfirmationNeed = 9
    CanceledBySecondaryFactor = 10
    StateInEscrow = 11


class ConfirmationType(IntEnum):
    TRADE = 2
    MARKET_LISTING = 3
    PURCHASE = 12


COUNTRY = 'RU'  # страна аккаунта: в каких ценах с ним разговаривает магазин


class SteamUrl:
    API_URL = 'https://api.steampowered.com'
    COMMUNITY_URL = 'https://steamcommunity.com'
    STORE_URL = 'https://store.steampowered.com'
    LOGIN_URL = 'https://login.steampowered.com'
    CHECKOUT_URL = 'https://checkout.steampowered.com'


class Endpoints:
    CHAT_LOGIN = f'{SteamUrl.API_URL}/ISteamWebUserPresenceOAuth/Logon/v1'
    SEND_MESSAGE = f'{SteamUrl.API_URL}/ISteamWebUserPresenceOAuth/Message/v1'
    CHAT_LOGOUT = f'{SteamUrl.API_URL}/ISteamWebUserPresenceOAuth/Logoff/v1'
    CHAT_POLL = f'{SteamUrl.API_URL}/ISteamWebUserPresenceOAuth/Poll/v1'
