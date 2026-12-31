"""Расчёт цен. Все суммы в копейках."""

from steam.schemas import WalletInfo


JUNK_MARGIN = 1.06


def get_junk_price(market_minimum: int) -> int:
    """До этой цены предмет — мусор: таких лотов тысячи, и их никто не покупает."""
    return int(market_minimum * JUNK_MARGIN)


def format_rub(kopecks: int) -> str:
    """123456 -> '1 234,56 ₽'."""
    return f'{kopecks / 100:,.2f} ₽'.replace(',', ' ').replace('.', ',')


def calc_kf(buy_order: int, sell_order: int) -> float:
    """Спред: на сколько процентов продажа дороже покупки."""
    if buy_order <= 0:  # автобаев нет — считать спред не от чего
        return 0.0
    return round((sell_order - buy_order) / buy_order * 100, 2)


def get_buyer_price(seller_price: int, wallet: WalletInfo, publisher_fee_percent: float | None = None) -> int:
    """Сколько заплатит покупатель, если продавец хочет получить seller_price."""
    if publisher_fee_percent is None:
        publisher_fee_percent = wallet.publisher_fee_percent
    # Минимум маркета действует на ОБЕ комиссии по отдельности.
    # Проверено на живых лотах: 241 -> 241+85+85 = 411,
    # 944 -> 944+85+94 = 1123 (там процент от издательской уже больше минимума).
    steam_fee = max(int(seller_price * wallet.fee_percent), wallet.market_minimum)
    publisher_fee = max(int(seller_price * publisher_fee_percent), wallet.market_minimum) if publisher_fee_percent > 0 else 0
    return seller_price + steam_fee + publisher_fee


def get_seller_price(buyer_price: int, wallet: WalletInfo, publisher_fee_percent: float | None = None) -> int:
    """Максимальная цена продавца, при которой покупатель заплатит не больше buyer_price.

    Прямая формула Steam (цена продавца -> цена покупателя) однозначна и
    проверяема. Обратная — нет: когда упирается минимальная комиссия, шаг в
    одну копейку по цене продавца перестаёт давать шаг в копейку по цене
    покупателя, и итеративный подбор промахивается. Поэтому считаем прямую,
    а нужную цену находим бинарным поиском по ней.
    """
    minimum, increment = wallet.market_minimum, wallet.currency_increment

    if get_buyer_price(minimum, wallet, publisher_fee_percent) > buyer_price:
        return minimum  # дешевле маркет выставить не даст

    # Ищем максимальный base вида minimum + k * increment,
    # при котором покупатель платит не больше buyer_price.
    lo, hi = 0, max(0, (buyer_price - minimum) // increment)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if get_buyer_price(minimum + mid * increment, wallet, publisher_fee_percent) <= buyer_price:
            lo = mid
        else:
            hi = mid - 1

    return minimum + lo * increment
