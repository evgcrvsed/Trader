class SevenDaysHoldException(Exception):
    pass


class TooManyRequests(Exception):
    pass


class ApiException(Exception):
    pass


class LoginRequired(Exception):
    pass


class InvalidCredentials(Exception):
    pass


class CaptchaRequired(Exception):
    pass


class ConfirmationExpected(Exception):
    pass


class OrderRefused(Exception):
    """Steam не принял заявку, и дело не в предмете, а в аккаунте: остальные пробовать незачем."""


class PlayingElsewhere(ApiException):
    """Владелец сел играть сам, и Steam отключил нас."""


class ProxyConnectionError(Exception):
    pass
