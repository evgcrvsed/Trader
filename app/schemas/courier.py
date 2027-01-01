from datetime import datetime

from pydantic import BaseModel, ConfigDict


class CourierLotRead(BaseModel):
    """Лот курьера вместе с картинкой."""

    model_config = ConfigDict(from_attributes=True)

    listing_id: str
    courier: str
    price: int
    fee: int = 0
    gems: list[str]
    found_at: datetime
    is_announced: bool = False
    icon: str = ''


class CourierPurchaseRead(BaseModel):
    """Купленный курьер, из которого пора вынуть гемы."""

    model_config = ConfigDict(from_attributes=True)

    listing_id: str
    courier: str
    icon: str
    price: int
    gems: list[str]
    bought_at: datetime
