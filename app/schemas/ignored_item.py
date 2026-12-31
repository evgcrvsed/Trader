from datetime import datetime

from pydantic import BaseModel, ConfigDict


class IgnoredItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    market_hash_name: str
    price: int | None
    until: datetime
