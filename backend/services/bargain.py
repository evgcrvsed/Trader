from collections.abc import Collection, Iterable, Mapping
from dataclasses import replace
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from core.steam_tools import CardAverage
from db.session import get_db
from domain.bargains import STEAM, Bargain, GameCards, Precision, collect, count_drops, estimate_card, get_full_price, get_income
from domain.links import get_title
from domain.pricing import get_junk_price
from repositories.bargain import (
    CardAverageRepository,
    CardOfferRepository,
    CardSetRepository,
    GamePurchaseRepository,
    OfferPriceRepository,
    OwnedGameRepository,
)
from repositories.card_game import CardGameRepository
from schemas.bargain import CardRead, OfferPriceRead, OfferRead
from schemas.settings import BargainSettings
from services.market_item import MarketItemService
from services.settings import SettingsService
from steam.schemas import FoundItem, Offer

LIFETIME = timedelta(days=3)  # ценам карточек старше этого не верим: и дешёвая карточка могла подорожать, и дорогая подешеветь


class BargainService:
    """Игры со скидкой и карточки, которые из них выпадают."""

    def __init__(self, account_id: int) -> None:
        self.account_id = account_id
        self.items = MarketItemService()
        self.settings = SettingsService()

    # Распродажа

    def is_list_old(self, since: datetime, max_price: int) -> bool:
        """Пора ли читать список скидок: он устарел, или владелец готов платить больше, чем в прошлый раз."""
        state = self.settings.get_sale()
        return state.read_at is None or state.read_at < since or state.max_price < max_price

    def get_owned(self) -> set[str]:
        with get_db() as session:
            return self._get_owned(session)

    def _get_owned(self, session: Session) -> set[str]:
        """Список своих игр читаем редко, а свежую покупку раньше замечает тот, кто выбивает карточки.

        Купленное помним и сами: иногда Steam подолгу не показывает новую игру в списке.
        """
        fresh = {game.app_id for game in CardGameRepository(session, self.account_id).get_own()}
        bought = {app_id for row in GamePurchaseRepository(session, self.account_id).get_own() if row.is_paid for app_id in row.app_ids}
        return OwnedGameRepository(session, self.account_id).get_ids() | fresh | bought

    def save_offers(self, offers: Iterable[Offer], max_price: int) -> None:
        """Новый список вместо прежнего: скидка на то, чего в нём нет, уже кончилась. max_price — до какой цены его читали."""
        now = datetime.now(UTC)
        rows = {offer.id: offer.model_dump() | {'seen_at': now} for offer in offers}
        with get_db() as session:
            repo, prices = CardOfferRepository(session), OfferPriceRepository(session)
            known = prices.get_last()
            news = [
                {'offer_id': row['id'], 'price': row['price'], 'discount': row['discount']}
                for row in rows.values() if known.get(row['id']) != (row['price'], row['discount'])
            ] + [
                {'offer_id': offer.id, 'price': get_full_price(offer.price, offer.discount), 'discount': 0}
                for offer in repo.get_all() if offer.id not in rows and offer.price <= max_price
            ]
            prices.add_missing([row | {'since': now} for row in news])
            if rows:
                repo.save_all(list(rows.values()))
            repo.delete_old(now)

    def get_offer(self, offer_id: str) -> OfferRead | None:
        with get_db() as session:
            offer = CardOfferRepository(session).get_by_id(offer_id)
            return OfferRead.model_validate(offer) if offer else None

    def get_price_history(self, offer_ids: Collection[str]) -> dict[str, list[OfferPriceRead]]:
        """Как менялись цены игр с тех пор, как бот за ними следит."""
        with get_db() as session:
            history = OfferPriceRepository(session).get_history(offer_ids)
            return {offer_id: [OfferPriceRead.model_validate(row) for row in rows] for offer_id, rows in history.items()}

    def save_owned(self, app_ids: Collection[str]) -> None:
        if not app_ids:  # игры есть у каждого, кто торгует. Значит, Steam просто не ответил как надо
            return
        with get_db() as session:
            OwnedGameRepository(session, self.account_id).replace_all(app_ids)

    def add_owned(self, app_ids: Collection[str]) -> None:
        """Игру только что купили: советовать её больше незачем."""
        with get_db() as session:
            OwnedGameRepository(session, self.account_id).add_ids(app_ids)

    def save_averages(self, averages: Mapping[str, CardAverage]) -> None:
        """Примерные цены карточек, только для игр с распродажи. Пусто — узнать их не вышло."""
        wallet, lowest = self.items.get_wallet(), self._get_lowest_price()
        with get_db() as session:
            games = {app_id for offer in CardOfferRepository(session).get_cheap_first() for app_id in offer.app_ids}
            CardAverageRepository(session).replace_all([
                {
                    'app_id': app_id, 'name': average.name, 'size': average.size,
                    'income': get_income(average.price, wallet, lowest) * count_drops(average.size),
                }
                for app_id, average in averages.items() if app_id in games
            ])

    # Карточки

    def get_unknown_games(self, max_price: int, limit: int | None = None) -> list[str]:
        """Игры, карточки которых пора посмотреть на маркете, сначала самые многообещающие.

        Тех, что и по примерным ценам не окупаются, тут нет. Игра, о которой не известно ничего, идёт после них.
        """
        since = self.settings.get_sale().read_at or datetime.now(UTC)  # новый список скидок — новые цены
        with get_db() as session:
            fresh = CardSetRepository(session).get_fresh_ids(since) | self._get_owned(session)
            offers = self._get_offers(session, max_price)
            games = self._get_known(session, {app_id for offer in offers for app_id in offer.app_ids})
        bargains = [Bargain(offer, [games[app_id] for app_id in offer.app_ids if app_id in games]) for offer in offers]
        promising = sorted((bargain for bargain in bargains if bargain.has_hope), key=lambda bargain: bargain.profit, reverse=True)
        asked = [*(bargain.offer for bargain in promising), *(offer for offer in offers if not games.keys() >= set(offer.app_ids))]
        unknown = dict.fromkeys(app_id for offer in asked for app_id in offer.app_ids if app_id not in fresh)
        return list(unknown)[:limit]

    @staticmethod
    def _get_offers(session: Session, max_price: int) -> list[OfferRead]:
        """Предел цены владелец мог и понизить, а список читали ещё с прежним."""
        offers = [OfferRead.model_validate(offer) for offer in CardOfferRepository(session).get_cheap_first()]
        return [offer for offer in offers if offer.price <= max_price]

    @staticmethod
    def _get_known(session: Session, app_ids: Collection[str]) -> dict[str, GameCards]:
        """Что известно о карточках этих игр: лучше всего цены с маркета, а пока их нет, то примерные."""
        averages = CardAverageRepository(session).get_by_app()
        games = {
            app_id: GameCards(app_id, average.size, average.income, is_rough=True, name=average.name)
            for app_id, average in averages.items() if app_id in app_ids
        }
        return games | {
            app_id: GameCards(app_id, *sums, name=averages[app_id].name if app_id in averages else '')
            for app_id, sums in CardSetRepository(session).get_sums(app_ids, datetime.now(UTC) - LIFETIME).items()
        }

    def save_cards(self, app_ids: Collection[str], found: Iterable[FoundItem], currency: int) -> None:
        """Раскладывает карточки по играм. Номер игры стоит в начале названия: «357070-ULTAKAAR 03»."""
        sets: dict[str, dict[str, CardRead]] = {app_id: {} for app_id in app_ids}  # по названию: маркет может показать карточку и дважды
        for item in found:
            app_id, price = item.name.split('-', 1)[0], item.get_price(currency)
            if app_id in sets and price:
                look = item.look
                sets[app_id][item.name] = CardRead(
                    name=item.name, title=get_title(STEAM, item.name), kind=look.kind, icon=look.icon, price=price, lots=item.lots,
                )
        wallet, lowest, now = self.items.get_wallet(), self._get_lowest_price(), datetime.now(UTC)
        rows = []
        for app_id, found_cards in sets.items():
            cards = list(found_cards.values())
            game = collect(app_id, [estimate_card(card, None, wallet, lowest) for card in cards]) if cards else GameCards(app_id, 0, 0)
            rows.append({
                'app_id': app_id, 'cards': [card.model_dump() for card in cards], 'size': game.size, 'income': game.income,
                'checked_at': now,
            })
        with get_db() as session:
            CardSetRepository(session).save_all(rows)

    def get_counts(self, max_price: int) -> tuple[int, int]:
        """Про сколько игр распродажи уже понятно, окупятся ли они, и сколько их всего."""
        with get_db() as session:
            games = {app_id for offer in self._get_offers(session, max_price) for app_id in offer.app_ids} - self._get_owned(session)
        return len(games) - len(self.get_unknown_games(max_price)), len(games)

    # Что выгодно

    def _get_lowest_price(self) -> int:
        """Не дороже этого карточку не выставит продавец."""
        return max(get_junk_price(self.items.get_market_minimum()), (self.settings.get_trade().seller.min_price or 0) - 1)

    def get_bargains(self, max_price: int) -> list[Bargain]:
        """Расчёт по всем играм распродажи, где цены карточек хотя бы примерно известны. Сначала самые выгодные.

        Карточки загружаем только у тех, что окупаются по ценам лотов: продажи эту оценку могут лишь снизить.
        """
        with get_db() as session:
            offers = self._get_offers(session, max_price)
            games = self._get_known(session, {app_id for offer in offers for app_id in offer.app_ids} - self._get_owned(session))
        known = {app_id: game for app_id, game in games.items() if game.size}
        bargains = [Bargain(offer, [known[app_id] for app_id in offer.app_ids if app_id in known]) for offer in offers]
        bargains = [bargain for bargain in bargains if bargain.games]
        self.load_cards([bargain for bargain in bargains if bargain.profit > 0])
        return sorted(bargains, key=lambda bargain: bargain.profit, reverse=True)

    def get_recommended(self, settings: BargainSettings) -> list[Bargain]:
        """Что стоит купить: заработок достаточный, и цены карточек сверены с продажами."""
        bargains = self.get_bargains(settings.max_price)
        return [bargain for bargain in bargains if bargain.precision is Precision.SALES and bargain.is_good(settings.min_profit)]

    def load_cards(self, bargains: Iterable[Bargain]) -> None:
        """Добавляет карточки и пересчитывает доход по настоящим продажам, если их уже узнали."""
        bargains = [bargain for bargain in bargains if not all(game.cards or game.is_rough for game in bargain.games)]
        with get_db() as session:
            rows = CardSetRepository(session).get_cards({game.app_id for bargain in bargains for game in bargain.games})
        sets = {app_id: [CardRead.model_validate(card) for card in cards] for app_id, cards in rows.items()}
        names, since = {card.name for cards in sets.values() for card in cards}, datetime.now(UTC) - LIFETIME
        sales = {item.name: item for item in self.items.get_priced(STEAM, names) if item.sold_checked_at and item.sold_checked_at >= since}
        wallet, lowest = self.items.get_wallet(), self._get_lowest_price()
        full = {
            app_id: collect(app_id, [estimate_card(card, sales.get(card.name), wallet, lowest) for card in cards])
            for app_id, cards in sets.items()
        }
        for bargain in bargains:
            bargain.games = [replace(full[game.app_id], name=game.name) if game.app_id in full else game for game in bargain.games]

    def get_unchecked_cards(self, max_price: int, min_profit: int, limit: int) -> list[str]:
        """Карточки самых многообещающих игр, о продажах которых ещё не узнавали: спрашивать обо всех слишком долго."""
        known = self.items.get_with_sales(STEAM, datetime.now(UTC) - LIFETIME)  # и те, чью страницу Steam не отдал: иначе спрашивали бы о них по кругу
        found: dict[str, None] = {}
        for bargain in self.get_bargains(max_price):
            if bargain.profit < min_profit or len(found) >= limit:
                break
            for game in bargain.games:
                found |= {card.card.name: None for card in game.cards if card.card.name not in known}
        return list(found)[:limit]
