from core.language import TranslatedError


class SevenDaysHoldException(TranslatedError):
    pass


class TooManyRequests(TranslatedError):
    pass


class ApiException(TranslatedError):
    pass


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


class PlayingElsewhere(ApiException):
    """Владелец сел играть сам, и Steam отключил нас."""


class ProxyConnectionError(TranslatedError):
    pass
