from bots.base import BaseBot
from core.language import tr
from core.telegram import IMPORTANT
from domain.pricing import format_rub
from services.account import AccountService
from services.deal import DealService
from services.inventory import InventoryService
from steam.client import SteamClient
from steam.schemas import Deal

OLD_PAGES = 10  # столько старых страниц за круг, чтобы не нагружать Steam


class HistoryBot(BaseBot):
    """Переносит покупки и продажи из Steam в базу: новые сразу, старые понемногу каждый круг."""

    name = 'Сделки'

    def __init__(
        self, account_id: int, steam: SteamClient, deals: DealService, accounts: AccountService, inventories: InventoryService,
    ) -> None:
        super().__init__(steam)
        self.account_id = account_id
        self.deals = deals
        self.accounts = accounts
        self.inventories = inventories
        self.is_brief = False  # только новые сделки, старые подождут следующего круга

    def process(self) -> None:
        self._load_new()
        if not self.is_brief:
            self._load_old()

    def _load_new(self) -> None:
        """Сохраняем, только когда дочитали до известных: сорвись мы посередине, между ними навсегда осталась бы дыра."""
        self.show('Смотрю, что купили и продали')
        is_first_time = not self.deals.has_any(self.account_id)
        fresh: list[Deal] = []
        page = 1
        while deals := self.steam.market.get_deals(page):
            fresh += deals
            if is_first_time or self.deals.has_known(self.account_id, deals):
                break
            page += 1
        added = self.deals.save(self.account_id, fresh)
        if not is_first_time:
            self._tell(added)
        if added and (wallet := self.steam.get_wallet_info()):  # в последнюю очередь: если тут сорвётся, рассказать уже успели
            self.accounts.save_balance(self.account_id, wallet.balance)

    def _tell(self, added: list[Deal]) -> None:
        costs = self._get_costs() if any(deal.is_sale for deal in added) else {}
        for deal in reversed(added):
            cost = costs.get((deal.app_id, deal.name, deal.made_at))
            self.log.info('%s: %s', deal.look.title or deal.name, describe(deal, cost), extra=IMPORTANT)
            if not deal.is_sale:
                self.inventories.forget(deal.app_id)  # в сохранённом снимке этого предмета ещё нет

    def _get_costs(self) -> dict[tuple, int]:
        """За сколько были куплены проданные предметы: игра, название и время продажи -> цена покупки."""
        sold = [trade for trade in self.deals.get_trades() if trade.sale and trade.purchase and trade.sale.account_id == self.account_id]
        return {(trade.sale.app_id, trade.sale.name, trade.sale.made_at): trade.purchase.money for trade in sold}

    def _load_old(self) -> None:
        """Новые сделки сдвигают старые на страницы дальше, поэтому пропустить ничего нельзя, только прочитать дважды."""
        page = self.accounts.get(self.account_id).old_deals_page
        if page is None:
            return
        for page in range(page, page + OLD_PAGES):
            self.show('Загружаю старую историю сделок')
            deals = self.steam.market.get_deals(page)
            if deals is None:
                self.accounts.set_old_deals_page(self.account_id, None)
                self.log.info('История загружена целиком')
                return
            self.deals.save(self.account_id, deals)
            self.accounts.set_old_deals_page(self.account_id, page + 1)
        if deals:
            self.log.info('История загружена с %s', deals[-1].made_at.astimezone().strftime('%d.%m.%Y'))


def describe(deal: Deal, cost: int | None) -> str:
    """cost — за сколько покупали проданное. None — не покупали: выпало само или куплено давно."""
    money = format_rub(deal.money)
    if not deal.is_sale:
        return tr('куплен за %s', money)
    if cost is None:
        return tr('продан, получили %s', money)
    profit = deal.money - cost
    if profit < 0:
        return tr('продан, получили %s. Купили за %s, потеряли %s', money, format_rub(cost), format_rub(-profit))
    return tr('продан, получили %s. Купили за %s, заработали %s', money, format_rub(cost), format_rub(profit))
