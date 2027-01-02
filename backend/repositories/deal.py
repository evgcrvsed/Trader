from collections.abc import Collection
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from domain.bargains import STEAM
from domain.deals import Event
from models import Deal
from repositories.base import BaseRepository


class DealRepository(BaseRepository[Deal]):
    def __init__(self, session: Session):
        super().__init__(session, Deal)

    def save_new(self, rows: list[dict]) -> set[tuple]:
        """Добавляет сделки, которых ещё нет, и возвращает, какие добавились: (лот, продажа ли, когда)."""
        if not rows:
            return set()
        stmt = insert(Deal).values(rows).on_conflict_do_nothing().returning(Deal.listing_id, Deal.is_sale, Deal.made_at)
        return {tuple(row) for row in self.session.execute(stmt)}

    def get_keys(self, account_id: int, listing_ids: set[str]) -> set[tuple]:
        query = select(Deal.listing_id, Deal.is_sale, Deal.made_at).where(Deal.account_id == account_id, Deal.listing_id.in_(listing_ids))
        return {tuple(row) for row in self.session.execute(query)}

    def get_events(self, app_ids: Collection[str] | None = None) -> list[Event]:
        columns = (Deal.id, Deal.account_id, Deal.app_id, Deal.name, Deal.is_sale, Deal.money, Deal.made_at, Deal.hold_days)
        query = select(*columns).order_by(Deal.made_at, Deal.id)
        if app_ids is not None:
            query = query.where(Deal.app_id.in_(app_ids))
        return [Event(*row) for row in self.session.execute(query)]

    def get_last_id(self) -> int:
        return self.session.scalar(select(func.max(Deal.id))) or 0

    def get_contexts(self, app_ids: Collection[str]) -> dict[str, str]:
        """В каком инвентаре лежат предметы игры."""
        query = select(Deal.app_id, func.max(Deal.context_id)).where(Deal.app_id.in_(app_ids), Deal.context_id != '').group_by(Deal.app_id)
        return dict(self.session.execute(query).tuples().all())

    def get_by_ids(self, ids: list[int]) -> list[Deal]:
        return list(self.session.scalars(select(Deal).where(Deal.id.in_(ids))).all())

    def get_card_sales(self, account_id: int, game_ids: Collection[str]) -> list[tuple[str, datetime, int]]:
        """Продажи карточек этих игр: игра, когда и сколько получили. Номер игры стоит в начале названия карточки."""
        game_id = func.split_part(Deal.name, '-', 1)
        query = select(game_id, Deal.made_at, Deal.money).where(
            Deal.account_id == account_id, Deal.is_sale, Deal.app_id == STEAM, game_id.in_(game_ids),
        )
        return list(self.session.execute(query).tuples().all())

    def has_any(self, account_id: int) -> bool:
        return self.session.scalar(select(func.count()).where(Deal.account_id == account_id)) > 0
