from typing import Annotated

from pydantic import StringConstraints

MarketUrl = Annotated[
    str, StringConstraints(pattern=r'^https://steamcommunity\.com/market/listings/\d+/[^/?#]+$'),
]
