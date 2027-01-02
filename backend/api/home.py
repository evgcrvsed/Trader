from datetime import datetime, timedelta

from fastapi import APIRouter

from api.common import Farm, get_game_title, pick_account
from api.deals import load_trades, sum_days, view
from api.journal import find_problems
from domain.deals import count_unsold
from schemas.account import AccountRead
from schemas.settings import ParserSettings, TradeSettings
from services.bargain import BargainService
from services.card import CardService
from services.courier import CourierService
from services.ignored_item import IgnoredItemService
from services.lot import LotService
from services.market_item import MarketItemService
from services.order import OrderService
from services.settings import SettingsService

DAYS = 14
EVENTS = 8

router = APIRouter()


@router.get('/home')
def get_home(farm: Farm):
    trade, account = SettingsService().get_trade(), pick_account()
    lots = LotService().get_all()
    trades = load_trades(lots)
    orders = OrderService(account.id) if account else None
    standing = orders.get_standing() if orders else []
    bought = orders.get_purchases() if orders else []
    cards = CardService(account.id).get_all() if account else []
    couriers = CourierService()
    checked, total = couriers.get_counts()
    good = [deal for deal in couriers.get_deals(MarketItemService().get_wallet()) if deal.profit > 0]
    now = datetime.now().astimezone()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)

    def get_income(since: datetime) -> int:
        return sum(deal.sale.money for deal in trades if deal.sale and deal.sale.made_at >= since)

    return {
        'money': {
            'today': get_income(today),
            'month': get_income(now - timedelta(days=30)),
            'profit': sum(deal.profit or 0 for deal in trades),
            'bought_profit': sum(deal.profit or 0 for deal in bought),
        },
        'selling': {
            'is_on': trade.seller.is_on, 'lots': len(lots), 'income': sum(lot.seller_price for lot in lots),
            # Только что выставленное бот подтверждает сам за минуты, поэтому о нём не тревожим
            'waiting': sum(lot.is_waiting and lot.listed_at < now - timedelta(minutes=10) for lot in lots),
            'skipped': len(IgnoredItemService().get_active()),
        },
        'buying': {
            'is_on': trade.buyer.is_on, 'standing': len(standing), 'total': sum(order.price for order in standing),
            'bought': len(bought), 'unsold': count_unsold(bought),
        },
        'parser': {'is_on': trade.parser.is_on, 'game': get_current_game(trade.parser)},
        'couriers': {
            'is_on': trade.parser.couriers, 'checked': checked, 'total': total, 'good': len(good), 'bought': len(couriers.get_bought()),
        },
        'cards': {
            'is_on': trade.cards.is_on, 'left': sum(game.drops_left for game in cards), 'dropped': sum(game.dropped for game in cards),
            'activity': farm.activity,
        },
        'bargains': get_bargains_summary(trade, account),
        'problems': find_problems(),
        'events': view(trades[:EVENTS], {deal.purchase.id for deal in bought}),
        'days': sum_days(trades, DAYS),
    }


def get_current_game(settings: ParserSettings) -> dict | None:
    """Какую игру парсер собирает сейчас. None — собраны все."""
    service = MarketItemService()
    game = service.get_next_game(service.get_games_to_scan(settings), settings.portion)
    return {'title': get_game_title(game.app_id), 'done': game.next_start, 'total': game.total} if game else None


def get_bargains_summary(trade: TradeSettings, account: AccountRead | None) -> dict:
    """Расчёт по всем играм распродажи небыстрый, поэтому для главной хватает счёта."""
    known, total = BargainService(account.id).get_counts(trade.bargains.max_price) if account else (0, 0)
    return {'is_on': trade.bargains.is_on, 'known': known, 'total': total}
