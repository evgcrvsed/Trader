from datetime import datetime

from pydantic import BaseModel, ConfigDict


class OfferRead(BaseModel):
    """Игра или набор игр со скидкой."""

    model_config = ConfigDict(from_attributes=True)

    id: str  # как в адресе магазина: app/357070 или sub/66335
    name: str
    image: str
    price: int
    discount: int
    app_ids: list[str]
    ends_at: datetime | None = None  # до какого времени скидка
    package_id: int | None = None  # по этому номеру её кладут в корзину


class CardRead(BaseModel):
    """Карточка игры на маркете."""

    name: str
    title: str
    kind: str
    icon: str
    price: int  # самый дешёвый лот
    lots: int


class OfferPriceRead(BaseModel):
    """С какого времени игра стоила столько."""

    model_config = ConfigDict(from_attributes=True)

    since: datetime
    price: int
    discount: int


class GamePurchaseRead(BaseModel):
    """Игра, которую купили ради карточек."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    offer_id: str
    name: str
    image: str
    app_ids: list[str]
    price: int
    bought_at: datetime
    is_auto: bool
    is_paid: bool
    is_empty: bool = False  # давно куплена, а карточек в ней Steam так и не показал


class SaleState(BaseModel):
    """Что бот помнит о распродаже между запусками."""

    read_at: datetime | None = None  # когда читали список скидок. None — пора читать
    max_price: int = 0  # и до какой цены
    is_told: bool = True  # об итогах уже написали
