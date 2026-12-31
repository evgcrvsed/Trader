"""Проверенные ответы Steam: боты работают с ними, а не с сырыми словарями."""

from __future__ import annotations

from typing import Any

from pydantic import AliasChoices, AliasPath, BaseModel, ConfigDict, Field, ValidationInfo, field_validator

from steam.utils import parse_rub

NO_ORDERS = 0
NO_SELLERS = 9_999_999


class SteamSchema(BaseModel):
    model_config = ConfigDict(
        frozen=True, coerce_numbers_to_str=True, validate_by_name=True, validate_by_alias=True,
    )


class WalletInfo(SteamSchema):
    """Комиссии маркета и баланс из g_rgWalletInfo, суммы в копейках."""

    balance: int = Field(0, validation_alias='wallet_balance')
    fee_percent: float = Field(0.05, validation_alias='wallet_fee_percent')
    fee_minimum: int = Field(1, validation_alias='wallet_fee_minimum')
    fee_base: int = Field(0, validation_alias='wallet_fee_base')
    market_minimum: int = Field(1, validation_alias='wallet_market_minimum')
    currency_increment: int = Field(1, validation_alias='wallet_currency_increment')
    publisher_fee_percent: float = Field(0.10, validation_alias='wallet_publisher_fee_percent_default')


class OrderBook(SteamSchema):
    """Лучшие цены предмета на маркете, в копейках."""

    buy_order: int = Field(
        NO_ORDERS, validation_alias=AliasChoices('highest_buy_order', 'amtMaxBuyOrder'),
    )
    sell_order: int = Field(
        NO_SELLERS, validation_alias=AliasChoices('lowest_sell_order', 'amtMinSellOrder'),
    )
    currency: int | None = Field(None, validation_alias='eCurrency')

    @field_validator('buy_order', 'sell_order', mode='before')
    @classmethod
    def empty_means_nobody(cls, value: Any, info: ValidationInfo) -> Any:
        return value or cls.model_fields[info.field_name].default


class SellListing(SteamSchema):
    listing_id: str
    buyer_pay: str
    need_confirmation: bool = False
    market_hash_name: str = Field(validation_alias=AliasPath('description', 'market_hash_name'))
    app_id: str = Field(validation_alias=AliasPath('description', 'appid'))
    context_id: str = Field(validation_alias=AliasPath('description', 'contextid'))

    @property
    def price(self) -> int:
        return parse_rub(self.buyer_pay)


class BuyOrder(SteamSchema):
    order_id: str
    item_name: str
    price: str
    quantity: int


class MarketListings(SteamSchema):
    sell_listings: dict[str, SellListing]
    buy_orders: dict[str, BuyOrder]


class InventoryItem(SteamSchema):
    asset_id: str = Field(validation_alias='id')
    app_id: str = Field(validation_alias='appid')
    context_id: str = Field(validation_alias='contextid')
    market_hash_name: str
    marketable: bool
    amount: int


class BuyOrderResult(SteamSchema):
    success: int
    order_id: str | None = Field(None, validation_alias='buy_orderid')
    message: str | None = None
