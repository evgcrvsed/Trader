from collections.abc import Collection
from dataclasses import replace
from datetime import datetime
from typing import ClassVar

from db.session import get_db
from domain.deals import Trade, match
from repositories.deal import DealRepository
from schemas.deal import DealRead
from steam.schemas import Deal


class DealService:
    """История покупок и продаж."""

    _trades: ClassVar[dict[frozenset[str] | None, tuple[int, list[Trade]]]] = {}  # сводить всю историю небыстро, а меняется она редко

    def has_any(self, account_id: int) -> bool:
        with get_db() as session:
            return DealRepository(session).has_any(account_id)

    def has_known(self, account_id: int, deals: list[Deal]) -> bool:
        """Есть ли среди них уже сохранённые."""
        with get_db() as session:
            known = DealRepository(session).get_keys(account_id, {deal.listing_id for deal in deals})
            return any((deal.listing_id, deal.is_sale, deal.made_at) in known for deal in deals)

    def save(self, account_id: int, deals: list[Deal]) -> list[Deal]:
        """Запоминает сделки и возвращает те, которых ещё не было."""
        rows = [
            {
                'account_id': account_id,
                'listing_id': deal.listing_id,
                'is_sale': deal.is_sale,
                'made_at': deal.made_at,
                'money': deal.money,
                'app_id': deal.app_id,
                'context_id': deal.context_id,
                'hold_days': deal.hold_days,
                'name': deal.name,
                **deal.look.model_dump(exclude={'details'}),
            }
            for deal in deals
        ]
        with get_db() as session:
            added = DealRepository(session).save_new(rows)
        return [deal for deal in deals if (deal.listing_id, deal.is_sale, deal.made_at) in added]

    def get_trades(self, app_ids: Collection[str] | None = None) -> list[Trade]:
        """Сделки целиком, сначала свежие. Без app_ids — по всем играм."""
        games = None if app_ids is None else frozenset(app_ids)
        with get_db() as session:
            repo = DealRepository(session)
            last_id, known = repo.get_last_id(), self._trades.get(games)
            if known is None or known[0] != last_id:
                trades = sorted(match(repo.get_events(app_ids)), key=lambda trade: trade.last.made_at, reverse=True)
                known = self._trades[games] = last_id, trades
        return [replace(trade) for trade in known[1]]  # каждому свои: лоты к сделкам приписывает тот, кто их показывает

    def get_contexts(self, app_ids: Collection[str]) -> dict[str, str]:
        """В каком инвентаре лежит купленное: номер игры -> номер инвентаря."""
        with get_db() as session:
            return DealRepository(session).get_contexts(app_ids)

    def get_card_sales(self, account_id: int, game_ids: Collection[str]) -> list[tuple[str, datetime, int]]:
        """Продажи карточек этих игр: игра, когда и сколько получили."""
        with get_db() as session:
            return DealRepository(session).get_card_sales(account_id, game_ids)

    def get_items(self, trades: list[Trade]) -> dict[int, DealRead]:
        """Картинки и описания предметов: номер последнего события сделки -> предмет."""
        with get_db() as session:
            deals = DealRepository(session).get_by_ids([trade.last.id for trade in trades])
            return {deal.id: DealRead.model_validate(deal) for deal in deals}
