from pydantic import BaseModel, ConfigDict


class DealRead(BaseModel):
    """Как показать предмет сделки в кабинете."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    app_id: str
    name: str
    title: str
    kind: str
    icon: str
