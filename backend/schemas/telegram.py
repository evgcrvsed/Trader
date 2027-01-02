from typing import Annotated

from pydantic import BaseModel, StringConstraints


class TelegramSettings(BaseModel):
    """Куда присылать важное из лога."""

    token: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r'^\d+:[\w-]{30,}$')]
    chat_id: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r'^(-?\d+|@\w+)$')]
