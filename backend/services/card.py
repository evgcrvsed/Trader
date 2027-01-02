from datetime import UTC, datetime

from db.session import get_db
from models import CardGame
from repositories.bargain import GamePurchaseRepository
from repositories.card_game import CardGameRepository
from schemas.card import CardGameRead
from steam.schemas import CardDrops


class CardService:
    """Игры, в которых выпадают карточки: сколько осталось и сколько бот уже добыл."""

    def __init__(self, account_id: int) -> None:
        self.account_id = account_id

    def get_all(self) -> list[CardGameRead]:
        with get_db() as session:
            return [CardGameRead.model_validate(game) for game in CardGameRepository(session, self.account_id).get_own()]

    def choose(self, app_id: str, is_allowed: bool) -> None:
        """Владелец сам решил, выбивать ли карточки в этой игре."""
        with get_db() as session:
            if game := CardGameRepository(session, self.account_id).get_by_id((self.account_id, app_id)):
                game.is_allowed, game.skip_until = is_allowed, None

    def set_image(self, app_id: str, image: str) -> None:
        with get_db() as session:
            CardGameRepository(session, self.account_id).get_by_id((self.account_id, app_id)).image = image

    def put_aside(self, app_id: str, until: datetime) -> None:
        """Карточки в игре не падают: до этого времени её не трогаем."""
        with get_db() as session:
            CardGameRepository(session, self.account_id).get_by_id((self.account_id, app_id)).skip_until = until

    def save(self, found: list[CardDrops], refunds: dict[str, datetime]) -> dict[str, int]:
        """Записывает, что показал Steam. Возвращает, в каких играх с прошлого раза выпали карточки и сколько: номер игры -> число.

        refunds — до какого времени можно вернуть недавно купленные игры.
        """
        news = {}
        with get_db() as session:
            repo = CardGameRepository(session, self.account_id)
            known = {game.app_id: game for game in repo.get_own()}
            bought = {app_id for row in GamePurchaseRepository(session, self.account_id).get_own() for app_id in row.app_ids}
            for row in found:
                game = known.get(row.app_id)
                if game is None and not row.drops_left:  # выбита ещё до нас
                    continue
                if game is None:
                    game = repo.add(CardGame(account_id=self.account_id, app_id=row.app_id, dropped=0, drops_left=row.drops_left))
                    game.is_allowed = row.app_id in bought or None  # купили ради карточек: беречь право вернуть деньги незачем
                if row.drops_left < game.drops_left:
                    news[row.app_id] = game.drops_left - row.drops_left
                    game.dropped += news[row.app_id]
                    game.dropped_at = datetime.now(UTC)
                game.name, game.drops_left, game.hours = row.name, row.drops_left, row.hours
                game.refund_until, game.checked_at = refunds.get(row.app_id), datetime.now(UTC)
        return news
