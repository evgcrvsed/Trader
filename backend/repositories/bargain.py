from collections.abc import Collection
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from models import CardAverage, CardOffer, CardSet, GamePurchase, OfferPrice, OwnedGame
from repositories.base import BaseRepository


class CardOfferRepository(BaseRepository[CardOffer]):
    def __init__(self, session: Session):
        super().__init__(session, CardOffer)

    def save_all(self, rows: list[dict]) -> None:
        stmt = insert(CardOffer)
        fields = {name: stmt.excluded[name] for name in ('name', 'image', 'price', 'discount', 'app_ids', 'seen_at', 'ends_at')}
        fields['package_id'] = func.coalesce(stmt.excluded.package_id, CardOffer.package_id)  # номер не меняется, а узнать его удаётся не всегда
        self.session.execute(stmt.on_conflict_do_update(index_elements=['id'], set_=fields), rows)

    def delete_old(self, before: datetime) -> None:
        self.session.execute(delete(CardOffer).where(CardOffer.seen_at < before))

    def get_cheap_first(self) -> list[CardOffer]:
        """То, что и сейчас продают со скидкой: срок части скидок мог уже выйти."""
        is_on_sale = CardOffer.ends_at.is_(None) | (CardOffer.ends_at > func.now())
        return list(self.session.scalars(select(CardOffer).where(is_on_sale).order_by(CardOffer.price, CardOffer.id)).all())


class OfferPriceRepository(BaseRepository[OfferPrice]):
    def __init__(self, session: Session):
        super().__init__(session, OfferPrice)

    def get_last(self) -> dict[str, tuple[int, int]]:
        """Последние известные цена и скидка каждой игры."""
        query = select(OfferPrice.offer_id, OfferPrice.price, OfferPrice.discount)
        query = query.distinct(OfferPrice.offer_id).order_by(OfferPrice.offer_id, OfferPrice.since.desc())
        return {offer_id: (price, discount) for offer_id, price, discount in self.session.execute(query)}

    def get_history(self, offer_ids: Collection[str]) -> dict[str, list[OfferPrice]]:
        query = select(OfferPrice).where(OfferPrice.offer_id.in_(offer_ids)).order_by(OfferPrice.since)
        history: dict[str, list[OfferPrice]] = {}
        for row in self.session.scalars(query):
            history.setdefault(row.offer_id, []).append(row)
        return history


class CardSetRepository(BaseRepository[CardSet]):
    def __init__(self, session: Session):
        super().__init__(session, CardSet)

    def save_all(self, rows: list[dict]) -> None:
        stmt = insert(CardSet)
        fields = {name: stmt.excluded[name] for name in ('cards', 'size', 'income', 'checked_at')}
        self.session.execute(stmt.on_conflict_do_update(index_elements=['app_id'], set_=fields), rows)

    def get_fresh_ids(self, since: datetime) -> set[str]:
        return set(self.session.scalars(select(CardSet.app_id).where(CardSet.checked_at >= since)).all())

    def get_sums(self, app_ids: Collection[str], since: datetime) -> dict[str, tuple[int, int]]:
        """Размер набора и сколько за него придёт: без самих карточек, они весят намного больше."""
        query = select(CardSet.app_id, CardSet.size, CardSet.income).where(CardSet.app_id.in_(app_ids), CardSet.checked_at >= since)
        return {app_id: (size, income) for app_id, size, income in self.session.execute(query)}

    def get_cards(self, app_ids: Collection[str]) -> dict[str, list[dict]]:
        query = select(CardSet.app_id, CardSet.cards).where(CardSet.app_id.in_(app_ids))
        return dict(self.session.execute(query).tuples().all())


class CardAverageRepository(BaseRepository[CardAverage]):
    def __init__(self, session: Session):
        super().__init__(session, CardAverage)

    def replace_all(self, rows: list[dict]) -> None:
        self.session.execute(delete(CardAverage))
        self.add_missing(rows)

    def get_by_app(self) -> dict[str, CardAverage]:
        return {average.app_id: average for average in self.session.scalars(select(CardAverage))}


class OwnedGameRepository(BaseRepository[OwnedGame]):
    def __init__(self, session: Session, account_id: int):
        super().__init__(session, OwnedGame)
        self.account_id = account_id

    def replace_all(self, app_ids: Collection[str]) -> None:
        self.session.execute(delete(OwnedGame).where(OwnedGame.account_id == self.account_id))
        self.add_ids(app_ids)

    def add_ids(self, app_ids: Collection[str]) -> None:
        self.add_missing([{'account_id': self.account_id, 'app_id': app_id} for app_id in app_ids])

    def delete_ids(self, app_ids: Collection[str]) -> None:
        self.session.execute(delete(OwnedGame).where(OwnedGame.account_id == self.account_id, OwnedGame.app_id.in_(app_ids)))

    def get_ids(self) -> set[str]:
        return set(self.session.scalars(select(OwnedGame.app_id).where(OwnedGame.account_id == self.account_id)).all())


class GamePurchaseRepository(BaseRepository[GamePurchase]):
    def __init__(self, session: Session, account_id: int):
        super().__init__(session, GamePurchase)
        self.account_id = account_id

    def get_own(self) -> list[GamePurchase]:
        """Сначала свежие."""
        query = select(GamePurchase).where(GamePurchase.account_id == self.account_id).order_by(GamePurchase.bought_at.desc())
        return list(self.session.scalars(query).all())

    def get_auto_spent(self, since: datetime) -> int:
        """Сколько бот потратил сам, без владельца."""
        query = select(func.coalesce(func.sum(GamePurchase.price), 0)).where(
            GamePurchase.account_id == self.account_id, GamePurchase.is_auto, GamePurchase.bought_at >= since,
        )
        return self.session.scalar(query)
