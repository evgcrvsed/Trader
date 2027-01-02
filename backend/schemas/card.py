from datetime import datetime

from pydantic import BaseModel, ConfigDict


class CardGameRead(BaseModel):
    """Игра, в которой ещё выпадают карточки."""

    model_config = ConfigDict(from_attributes=True)

    app_id: str
    name: str
    image: str | None = None
    drops_left: int
    dropped: int = 0
    dropped_at: datetime | None = None
    hours: float
    refund_until: datetime | None = None
    skip_until: datetime | None = None
    is_allowed: bool | None = None
