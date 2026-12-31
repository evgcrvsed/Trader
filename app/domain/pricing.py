"""Расчёт цен. Все суммы в копейках."""

from steam.schemas import WalletInfo


def format_rub(kopecks: int) -> str:
    """123456 -> '1 234,56 ₽'."""
    return f'{kopecks / 100:,.2f} ₽'.replace(',', ' ').replace('.', ',')


def calc_kf(buy_order: int, sell_order: int) -> float:
    """Спред: на сколько процентов продажа дороже покупки."""
    if buy_order <= 0:  # автобаев нет — считать спред не от чего
        return 0.0
    return round((sell_order - buy_order) / buy_order * 100, 2)


def get_seller_price(buyer_price: int, wallet: WalletInfo, publisher_fee_percent: float | None = None) -> int:
    """Максимальная цена продавца, при которой покупатель заплатит не больше buyer_price.

    Прямая формула Steam (цена продавца -> цена покупателя) однозначна и
    проверяема. Обратная — нет: когда упирается минимальная комиссия, шаг в
    одну копейку по цене продавца перестаёт давать шаг в копейку по цене
    покупателя, и итеративный подбор промахивается. Поэтому считаем прямую,
    а нужную цену находим бинарным поиском по ней.
    """
    if publisher_fee_percent is None:
        publisher_fee_percent = wallet.publisher_fee_percent

    def buyer_pays(base: int) -> int:
        # Минимум fee_minimum действует на ОБЕ комиссии по отдельности.
        # Проверено на живых лотах: 241 -> 241+85+85 = 411,
        # 944 -> 944+85+94 = 1123 (там процент от издательской уже больше минимума).
        steam_fee = max(int(base * wallet.fee_percent), wallet.fee_minimum) + wallet.fee_base
        publisher_fee = max(int(base * publisher_fee_percent), wallet.fee_minimum) if publisher_fee_percent > 0 else 0
        return base + steam_fee + publisher_fee

    minimum, increment = wallet.market_minimum, wallet.currency_increment
    if buyer_pays(minimum) > buyer_price:
        return minimum  # дешевле маркет выставить не даст

    # Ищем максимальный base вида minimum + k * increment,
    # при котором покупатель платит не больше buyer_price.
    lo, hi = 0, max(0, (buyer_price - minimum) // increment)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if buyer_pays(minimum + mid * increment) <= buyer_price:
            lo = mid
        else:
            hi = mid - 1

    return minimum + lo * increment
