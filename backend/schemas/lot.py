from datetime import datetime

from pydantic import BaseModel, ConfigDict


class LotRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    listing_id: str
    account_id: int
    app_id: str
    name: str
    title: str
    kind: str
    details: str
    icon: str
    price: int
    seller_price: int
    is_waiting: bool
    listed_at: datetime
    best_order: int | None = None  # сколько сейчас дают за такой предмет в заявках на покупку. None — ещё не узнавали
    orders_count: int | None = None
    sold: int | None = None  # сколько раз такой купили за месяц. None — продаж ещё не узнавали
    usual_price: int | None = None  # за сколько его обычно покупают
