from collections import defaultdict
from collections.abc import Collection, Iterable
from dataclasses import replace
from datetime import UTC, datetime, timedelta

from db.session import get_db
from domain.deals import Trade, count_unsold
from domain.flips import MARKUP, Flip, estimate
from domain.orders import choose
from models import Order
from repositories.inventory import InventoryRepository
from repositories.lot import LotRepository
from repositories.market_item import MarketItemRepository
from repositories.order import OrderRepository
from schemas.market_item import ItemKey
from schemas.order import OrderRead
from schemas.settings import BuyerSettings
from services.deal import DealService
from services.market_item import MarketItemService
from steam.models import COMMON_CONTEXT, Game
from steam.schemas import BuyOrder

GRACE = timedelta(minutes=10)  # только что поставленной заявки в списке Steam может ещё не быть


class OrderService:
    """Заявки на покупку: какие стоят, какие стоит поставить и что по ним уже купили."""

    def __init__(self, account_id: int) -> None:
        self.account_id = account_id

    # Записи о заявках

    def get_standing(self) -> list[OrderRead]:
        with get_db() as session:
            return [OrderRead.model_validate(order) for order in OrderRepository(session).get_standing(self.account_id)]

    def is_used(self) -> bool:
        """Ставил ли бот на этом аккаунте заявки хоть раз."""
        with get_db() as session:
            return bool(OrderRepository(session).get_of(self.account_id))

    def start(self, flip: Flip) -> int:
        """Записываем до запроса к Steam: если ответ потеряется, заявка найдётся при сверке."""
        item = flip.item
        with get_db() as session:
            order = Order(account_id=self.account_id, app_id=item.app_id, name=item.name, price=flip.cost, best_order=item.buy_order)
            OrderRepository(session).add(order)
            session.flush()
            return order.id

    def accept(self, id_: int, order_id: str) -> None:
        with get_db() as session:
            OrderRepository(session).update(id_, order_id=order_id)

    def close(self, id_: int) -> None:
        with get_db() as session:
            OrderRepository(session).update(id_, closed_at=datetime.now(UTC))

    def forget(self, id_: int) -> None:
        """Steam заявку не принял."""
        with get_db() as session:
            repo = OrderRepository(session)
            repo.delete(repo.get_by_id(id_))

    def match(self, found: list[BuyOrder], is_whole: bool) -> tuple[set[ItemKey], set[ItemKey]]:
        """Приводит записи к тому, что стоит в Steam. Возвращает предметы, с которых заявки пропали и с которых их ещё не видно.

        is_whole — Steam показал все заявки. Иначе это только новые, и о более старых по такому списку судить нельзя.
        """
        self.recognize(found)
        ids = {order.order_id for order in found}
        now = datetime.now(UTC)
        gone, unseen = set(), set()
        with get_db() as session:
            standing = OrderRepository(session).get_standing(self.account_id)
            oldest = min((order.placed_at for order in standing if order.order_id in ids), default=now)
            for order in standing:
                if order.order_id in ids:
                    continue
                if order.placed_at > now - GRACE:
                    unseen.add(ItemKey(order.app_id, order.name))
                elif is_whole or order.order_id is None or order.placed_at > oldest:
                    order.closed_at = now
                    gone.add(ItemKey(order.app_id, order.name))
        return gone, unseen

    def recognize(self, found: list[BuyOrder]) -> None:
        """Находит среди заявок в Steam те, ответ на которые потерялся, и те, что мы считали снятыми."""
        ids = {order.order_id for order in found}
        unknown = {(order.app_id, order.name, order.price): order.order_id for order in found}
        with get_db() as session:
            repo = OrderRepository(session)
            standing = repo.get_standing(self.account_id)
            taken = {(order.app_id, order.name) for order in standing}
            for order in standing:
                if order.order_id is None:
                    order.order_id = unknown.get((order.app_id, order.name, order.price))
            for order in repo.get_closed(self.account_id, ids):
                id_ = order.order_id or unknown.get((order.app_id, order.name, order.price))
                if id_ and order.closed_at < datetime.now(UTC) - GRACE and (order.app_id, order.name) not in taken:
                    order.order_id, order.closed_at = id_, None
                    taken.add((order.app_id, order.name))

    # Что заказать и что купили

    def get_plan(self, settings: BuyerSettings, balance: int | None, paused: Iterable[ItemKey] = ()) -> list[Flip]:
        """Что сейчас стоит заказать, сначала самое выгодное. Пока такой предмет у нас есть, второй не берём.

        balance — дороже него Steam заявку не примет, paused — что сейчас поставить не выйдет.
        """
        items = {item.key: item for item in MarketItemService().get_candidates(None if settings.everywhere else settings.games)}
        prices = {order.key: order.price for order in self.get_standing()}
        for key in prices.keys() & items.keys():
            if items[key].buy_order == prices[key]:
                items[key].buy_order -= 1  # лучшая заявка — наша, сами себя не перебиваем
        for key in self._get_owned() | (set(paused) - prices.keys()):
            items.pop(key, None)

        wallet = MarketItemService().get_wallet()
        max_price = settings.max_price if balance is None else min(settings.max_price, balance)
        plan = choose((estimate(item, wallet) for item in items.values()), max_price, settings.min_profit)
        if self.get_unsold_money() >= settings.max_unsold:  # новых не ставим, а стоящие не снимаем: иначе дёргали бы их после каждой сделки
            plan = [flip for flip in plan if flip.item.key in prices]
        return plan

    def get_rough(self, orders: Iterable[OrderRead]) -> set[ItemKey]:
        """На какие из этих предметов мы знаем только примерную цену."""
        names: dict[str, list[str]] = defaultdict(list)
        for order in orders:
            names[order.app_id].append(order.name)
        return {item.key for app_id, group in names.items() for item in MarketItemService().get_priced(app_id, group) if item.is_rough}

    def get_flips(self, orders: Iterable[OrderRead], known: Iterable[Flip]) -> list[Flip]:
        """Расчёт по заявкам, которые уже стоят, с их настоящей ценой. known — что посчитано в плане, но оттуда предмет мог и выпасть."""
        orders, items = list(orders), MarketItemService()
        flips, wallet = {flip.item.key: flip for flip in known}, items.get_wallet()
        unknown: dict[str, list[str]] = defaultdict(list)
        for order in orders:
            if order.key not in flips:
                unknown[order.app_id].append(order.name)
        for app_id, names in unknown.items():
            flips |= {item.key: estimate(item, wallet) for item in items.get_priced(app_id, names)}
        return [replace(flips[order.key], cost=order.price) for order in orders if order.key in flips]

    @staticmethod
    def get_prospects(keys: Collection[ItemKey]) -> dict[ItemKey, Flip]:
        """За сколько сейчас можно продать эти предметы. О чём цены не знаем, того в ответе нет."""
        items, names = MarketItemService(), defaultdict(list)
        for key in keys:
            names[key.app_id].append(key.name)
        wallet = items.get_wallet()
        return {item.key: estimate(item, wallet) for app_id, group in names.items() for item in items.get_priced(app_id, group)}

    def get_purchases(self) -> list[Trade]:
        """Что купили по заявкам: тогда на предмете стояла наша и была не дешевле покупки."""
        orders: dict[ItemKey, list[OrderRead]] = defaultdict(list)
        with get_db() as session:
            for row in OrderRepository(session).get_of(self.account_id):
                order = OrderRead.model_validate(row)
                orders[order.key].append(order)

        def is_ours(trade: Trade) -> bool:
            bought = trade.purchase
            return any(
                order.placed_at <= bought.made_at and (order.closed_at is None or bought.made_at <= order.closed_at)
                and bought.money <= order.price
                for order in orders[bought.key]
            )

        return [trade for trade in self._get_trades() if trade.purchase and is_ours(trade)]

    def get_ripe_games(self, known: Collection[str]) -> list[Game]:
        """Игры кроме known, где лежит купленное по заявкам и Steam уже разрешает его продавать."""
        now = datetime.now(UTC)
        app_ids = {
            trade.purchase.app_id for trade in self.get_purchases()
            if trade.sale is None and trade.purchase.app_id not in known and trade.sellable_at <= now
        }
        contexts = DealService().get_contexts(app_ids)
        titles = {game.app_id: game.title for game in MarketItemService().get_games()}
        return [Game(app_id, contexts.get(app_id, COMMON_CONTEXT), titles.get(app_id) or app_id) for app_id in sorted(app_ids)]

    def get_unsold(self) -> set[ItemKey]:
        """Что купили по заявкам и ещё не продали."""
        return {trade.purchase.key for trade in self.get_purchases() if trade.sale is None}

    def get_unsold_money(self) -> int:
        """Сколько денег лежит в купленном по заявкам, но ещё не проданном."""
        return count_unsold(self.get_purchases())

    def _get_owned(self) -> set[ItemKey]:
        """Что купили и не продали, что стоит на маркете и что просто лежит в инвентаре."""
        unsold = {trade.purchase.key for trade in self._get_trades() if trade.sale is None}
        with get_db() as session:
            on_sale = {ItemKey(lot.app_id, lot.name) for lot in LotRepository(session).get_all() if lot.account_id == self.account_id}
            in_inventory = InventoryRepository(session, self.account_id).get_all_names()
            return unsold | on_sale | {ItemKey(*names) for names in in_inventory}

    def _get_trades(self) -> list[Trade]:
        return [trade for trade in DealService().get_trades() if trade.last.account_id == self.account_id]

    def get_highest_price(self, app_id: str, name: str, is_alone: bool) -> int | None:
        """Дороже этого купленное по заявке не выставляем. None — этот предмет бот не покупал, и правило не для него.

        Обычную цену за месяц могла уронить наша же дешёвая покупка, поэтому из двух берём большую: лишнее поправят чужие лоты.
        is_alone — чужих лотов нет, поправить некому, и тогда берём меньшую.
        """
        key = ItemKey(app_id, name)
        if key not in self.get_unsold():
            return None
        with get_db() as session:
            item = MarketItemRepository(session).get_by_id(key)
            prices = list(filter(None, (item.usual_price, item.year_price))) if item else []
            return int((min if is_alone else max)(prices) * MARKUP) if prices else None
