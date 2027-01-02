from core.language import TranslatedError


class SevenDaysHoldException(TranslatedError):
    pass


class TooManyRequests(TranslatedError):
    pass


class ApiException(TranslatedError):
    pass


class ListChanged(ApiException):
    """Пока читали список страница за страницей, в нём что-то купили."""


class LoginRequired(TranslatedError):
    pass


class InvalidCredentials(TranslatedError):
    pass


class CaptchaRequired(TranslatedError):
    pass


class ConfirmationExpected(TranslatedError):
    pass


class OrderRefused(TranslatedError):
    """Steam не принял заявку, и дело не в предмете, а в аккаунте: остальные пробовать незачем."""


class PurchaseRefused(TranslatedError):
    """Steam не продал игру. Деньги остались на балансе."""


class PurchaseUnclear(TranslatedError):
    """Оплату отправили, а чем она кончилась, Steam не сказал. Повторять нельзя: можно заплатить дважды."""


class PlayingElsewhere(ApiException):
    """Владелец сел играть сам, и Steam отключил нас."""


class ProxyConnectionError(TranslatedError):
    pass
