"""Настройки торговли. Цены в копейках."""

from pydantic import BaseModel, NonNegativeFloat, NonNegativeInt, PositiveInt

from steam.models import GameOptions


class SellerSettings(BaseModel):
    games: list[str] = [
        game.app_id for game in (
            GameOptions.STEAM, GameOptions.TF2, GameOptions.DOTA2, GameOptions.DST, GameOptions.RUST, GameOptions.SBOX,
        )
    ]
    min_price: NonNegativeInt = 270
    max_per_item: PositiveInt = 2


class SniperSettings(BaseModel):
    min_spread: NonNegativeFloat = 60
    max_buy_price: PositiveInt = 50_000
    cheap_price: NonNegativeInt = 1_000
    cheap_min_spread: NonNegativeFloat = 100
    max_buy_orders: PositiveInt = 850


class ParserSettings(BaseModel):
    game_id: str = GameOptions.SBOX.app_id
    pages: PositiveInt = 11


class TradeSettings(BaseModel):
    cancel_all_on_start: bool = True
    verbose_logs: bool = False
    seller: SellerSettings = SellerSettings()
    sniper: SniperSettings = SniperSettings()
    parser: ParserSettings = ParserSettings()
