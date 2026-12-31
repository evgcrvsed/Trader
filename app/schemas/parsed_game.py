from pydantic import BaseModel

from schemas.market_url import MarketUrl


class ParsedItemCreate(BaseModel):
    app_id: str
    url: MarketUrl
