from datetime import datetime

from pydantic import BaseModel, ConfigDict


class IgnoredItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    app_id: str
    market_hash_name: str
    title: str
    kind: str
    icon: str
    price: int | None
    until: datetime
