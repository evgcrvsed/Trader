from datetime import UTC, datetime, timedelta

from core.control import Stopper
from db.session import get_db
from repositories.inventory import InventoryRepository
from steam.client import SteamClient
from steam.models import Game
from steam.schemas import InventoryItem


class InventoryService:
    """Инвентари с памятью: пока снимок свежий, берём его из базы, а не у Steam."""

    PAUSE = 15  # чаще Steam инвентари не отдаёт

    def __init__(self, account_id: int, steam: SteamClient, stopper: Stopper, lifetime: timedelta) -> None:
        self.account_id = account_id
        self.steam = steam
        self.stopper = stopper
        self.lifetime = lifetime

    def get(self, game: Game) -> list[InventoryItem]:
        now = datetime.now(UTC)
        with get_db() as session:
            saved = InventoryRepository(session, self.account_id).get_fresh(game.app_id, now - self.lifetime)
            if saved:
                return [InventoryItem.model_validate(item) for item in saved.items.values()]
        try:
            items = self.steam.get_my_inventory(game)
        finally:
            self.stopper.pause(self.PAUSE)
        with get_db() as session:
            rows = {item.asset_id: item.model_dump() for item in items}
            InventoryRepository(session, self.account_id).save(game.app_id, rows, now)
        return items

    def remove(self, item: InventoryItem) -> None:
        """Предмет ушёл на маркет, в инвентаре его больше нет."""
        with get_db() as session:
            InventoryRepository(session, self.account_id).remove_item(item.app_id, item.asset_id)

    def forget(self, app_id: str) -> None:
        """Снятый лот вернулся в инвентарь под новым номером, поэтому загрузим его заново."""
        with get_db() as session:
            InventoryRepository(session, self.account_id).forget(app_id)
