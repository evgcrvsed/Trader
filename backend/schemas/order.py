from datetime import datetime

from pydantic import BaseModel, ConfigDict

from schemas.market_item import ItemKey


class OrderRead(BaseModel):
    """Наша заявка на покупку."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    app_id: str
    name: str
    price: int
    order_id: str | None
    placed_at: datetime
    closed_at: datetime | None

    @property
    def key(self) -> ItemKey:
        return ItemKey(self.app_id, self.name)
