from bots.base import BaseBot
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

    def process(self) -> None:
        self._load_new()
        self._load_old()

    def _load_new(self) -> None:
        """Сохраняем, только когда дочитали до известных: сорвись мы посередине, между ними навсегда осталась бы дыра."""
        is_first_time = not self.deals.has_any(self.account_id)
        fresh: list[Deal] = []
        page = 1
        while deals := self.steam.market.get_deals(page):
            fresh += deals
            if is_first_time or self.deals.has_known(self.account_id, deals):
                break
            page += 1
        added = self.deals.save(self.account_id, fresh)
        for deal in reversed([] if is_first_time else added):
            what = 'продан, получили' if deal.is_sale else 'куплен за'
            self.log.info('%s: %s %s', deal.look.title or deal.name, what, format_rub(deal.money), extra=IMPORTANT)
            if not deal.is_sale:
                self.inventories.forget(deal.app_id)  # в сохранённом снимке этого предмета ещё нет

    def _load_old(self) -> None:
        """Новые сделки сдвигают старые на страницы дальше, поэтому пропустить ничего нельзя, только прочитать дважды."""
        page = self.accounts.get(self.account_id).old_deals_page
        if page is None:
            return
        for page in range(page, page + OLD_PAGES):
            deals = self.steam.market.get_deals(page)
            if deals is None:
                self.accounts.set_old_deals_page(self.account_id, None)
                self.log.info('История загружена целиком')
                return
            self.deals.save(self.account_id, deals)
            self.accounts.set_old_deals_page(self.account_id, page + 1)
        if deals:
            self.log.info('История загружена с %s', deals[-1].made_at.astimezone().strftime('%d.%m.%Y'))
