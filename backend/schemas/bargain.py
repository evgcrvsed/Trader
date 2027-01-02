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


class CardRead(BaseModel):
    """Карточка игры на маркете."""

    name: str
    title: str
    kind: str
    icon: str
    price: int  # самый дешёвый лот
    lots: int
