from datetime import datetime

from pydantic import BaseModel, ConfigDict


class OrderRead(BaseModel):
    """Наша заявка на покупку."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    price: int
    order_id: str | None
    placed_at: datetime
    closed_at: datetime | None
