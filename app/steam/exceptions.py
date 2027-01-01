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
    """Steam не принял заявку. Часто дело во всём аккаунте, поэтому остальные пока не пробуем."""


class ProxyConnectionError(Exception):
    pass
