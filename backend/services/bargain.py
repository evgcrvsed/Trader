from collections.abc import Collection, Iterable, Mapping
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from core.steam_tools import CardAverage
from db.session import get_db
from domain.bargains import STEAM, Bargain, GameCards, collect, count_drops, estimate_card, get_income
from repositories.bargain import CardAverageRepository, CardOfferRepository, CardSetRepository, OwnedGameRepository
from schemas.bargain import CardRead, OfferRead
from services.market_item import MarketItemService
from steam.schemas import FoundItem, Offer

NEVER = datetime.min.replace(tzinfo=UTC)  # годится и узнанное когда угодно


class BargainService:
    """Игры со скидкой и карточки, которые из них выпадают."""

    def __init__(self, account_id: int) -> None:
        self.account_id = account_id
        self.items = MarketItemService()

    # Распродажа

    def is_list_old(self, since: datetime) -> bool:
        seen_at = self.get_seen_at()
        return seen_at is None or seen_at < since

    def get_seen_at(self) -> datetime | None:
        """Когда последний раз читали список скидок."""
        with get_db() as session:
            return CardOfferRepository(session).get_last_seen()

    def get_owned(self) -> set[str]:
        with get_db() as session:
            return OwnedGameRepository(session, self.account_id).get_ids()

    def save_offers(self, offers: Iterable[Offer]) -> None:
        """Новый список вместо прежнего: скидка на то, чего в нём нет, уже кончилась."""
        now = datetime.now(UTC)
        rows = {offer.id: offer.model_dump() | {'seen_at': now} for offer in offers}
        with get_db() as session:
            repo = CardOfferRepository(session)
            if rows:
                repo.save_all(list(rows.values()))
            repo.delete_old(now)

    def save_owned(self, app_ids: Collection[str]) -> None:
        with get_db() as session:
            OwnedGameRepository(session, self.account_id).replace_all(app_ids)

    def save_averages(self, averages: Mapping[str, CardAverage]) -> None:
        """Примерные цены карточек, только для игр с распродажи. Пусто — узнать их не вышло."""
        wallet, minimum = self.items.get_wallet(), self.items.get_market_minimum()
        with get_db() as session:
            games = {app_id for offer in CardOfferRepository(session).get_cheap_first() for app_id in offer.app_ids}
            CardAverageRepository(session).replace_all([
                {
                    'app_id': app_id, 'name': average.name, 'size': average.size,
                    'income': get_income(average.price, wallet, minimum) * count_drops(average.size),
                }
                for app_id, average in averages.items() if app_id in games
            ])

    # Карточки

    def get_unknown_games(self, since: datetime, limit: int | None = None) -> list[str]:
        """Игры, карточки которых пора посмотреть на маркете, сначала самые многообещающие.

        Тех, что и по примерным ценам не окупаются, тут нет. Игра, о которой не известно ничего, идёт после них.
        """
        with get_db() as session:
            fresh = CardSetRepository(session).get_fresh_ids(since) | OwnedGameRepository(session, self.account_id).get_ids()
            offers = [OfferRead.model_validate(offer) for offer in CardOfferRepository(session).get_cheap_first()]
            games = self._get_known(session, {app_id for offer in offers for app_id in offer.app_ids})
        bargains = [Bargain(offer, [games[app_id] for app_id in offer.app_ids if app_id in games]) for offer in offers]
        promising = sorted((bargain for bargain in bargains if bargain.has_hope), key=lambda bargain: bargain.profit, reverse=True)
        asked = [*(bargain.offer for bargain in promising), *(offer for offer in offers if not games.keys() >= set(offer.app_ids))]
        unknown = dict.fromkeys(app_id for offer in asked for app_id in offer.app_ids if app_id not in fresh)
        return list(unknown)[:limit]

    @staticmethod
    def _get_known(session: Session, app_ids: Collection[str]) -> dict[str, GameCards]:
        """Что известно о карточках этих игр: лучше всего цены с маркета, а пока их нет, то примерные."""
        games = {
            app_id: GameCards(app_id, average.size, average.income, is_rough=True, name=average.name)
            for app_id, average in CardAverageRepository(session).get_by_app().items() if app_id in app_ids
        }
        return games | {app_id: GameCards(app_id, *sums) for app_id, sums in CardSetRepository(session).get_sums(app_ids).items()}

    def save_cards(self, app_ids: Collection[str], found: Iterable[FoundItem], currency: int) -> None:
        """Раскладывает карточки по играм. Номер игры стоит в начале названия: «357070-ULTAKAAR 03»."""
        sets: dict[str, list[CardRead]] = {app_id: [] for app_id in app_ids}
        for item in found:
            app_id, price = item.name.split('-', 1)[0], item.get_price(currency)
            if app_id in sets and price:
                look = item.look
                sets[app_id].append(CardRead(name=item.name, title=look.title, kind=look.kind, icon=look.icon, price=price, lots=item.lots))
        wallet, minimum, now = self.items.get_wallet(), self.items.get_market_minimum(), datetime.now(UTC)
        rows = []
        for app_id, cards in sets.items():
            game = collect(app_id, [estimate_card(card, None, wallet, minimum) for card in cards]) if cards else GameCards(app_id, 0, 0)
            rows.append({
                'app_id': app_id, 'cards': [card.model_dump() for card in cards], 'size': game.size, 'income': game.income,
                'checked_at': now,
            })
        with get_db() as session:
            CardSetRepository(session).save_all(rows)

    def get_counts(self) -> tuple[int, int]:
        """Про сколько игр распродажи уже понятно, окупятся ли они, и сколько их всего."""
        with get_db() as session:
            owned = OwnedGameRepository(session, self.account_id).get_ids()
            games = {app_id for offer in CardOfferRepository(session).get_cheap_first() for app_id in offer.app_ids} - owned
        return len(games) - len(self.get_unknown_games(NEVER)), len(games)

    # Что выгодно

    def get_bargains(self) -> list[Bargain]:
        """Расчёт по всем играм распродажи, где цены карточек хотя бы примерно известны. Сначала самые выгодные.

        Карточки загружаем только у тех, что окупаются по ценам лотов: продажи эту оценку могут лишь снизить.
        """
        with get_db() as session:
            owned = OwnedGameRepository(session, self.account_id).get_ids()
            offers = [OfferRead.model_validate(offer) for offer in CardOfferRepository(session).get_cheap_first()]
            games = self._get_known(session, {app_id for offer in offers for app_id in offer.app_ids} - owned)
        known = {app_id: game for app_id, game in games.items() if game.size}
        bargains = [Bargain(offer, [known[app_id] for app_id in offer.app_ids if app_id in known]) for offer in offers]
        bargains = [bargain for bargain in bargains if bargain.games]
        self.load_cards([bargain for bargain in bargains if bargain.profit > 0])
        return sorted(bargains, key=lambda bargain: bargain.profit, reverse=True)

    def load_cards(self, bargains: Iterable[Bargain]) -> None:
        """Добавляет карточки и пересчитывает доход по настоящим продажам, если их уже узнали."""
        bargains = [bargain for bargain in bargains if not all(game.cards or game.is_rough for game in bargain.games)]
        with get_db() as session:
            rows = CardSetRepository(session).get_cards({game.app_id for bargain in bargains for game in bargain.games})
        sets = {app_id: [CardRead.model_validate(card) for card in cards] for app_id, cards in rows.items()}
        sales = {item.name: item for item in self.items.get_priced(STEAM, {card.name for cards in sets.values() for card in cards})}
        wallet, minimum = self.items.get_wallet(), self.items.get_market_minimum()
        full = {
            app_id: collect(app_id, [estimate_card(card, sales.get(card.name), wallet, minimum) for card in cards])
            for app_id, cards in sets.items()
        }
        for bargain in bargains:
            bargain.games = [full.get(game.app_id, game) for game in bargain.games]

    def get_unchecked_cards(self, min_profit: int, since: datetime, limit: int) -> list[str]:
        """Карточки самых многообещающих игр, о продажах которых ещё не узнавали: спрашивать обо всех слишком долго."""
        found: dict[str, None] = {}
        for bargain in self.get_bargains():
            if bargain.profit < min_profit or len(found) >= limit:
                break
            for game in bargain.games:
                found |= {card.card.name: None for card in game.cards if card.item is None or card.item.sold_checked_at < since}
        return list(found)[:limit]
