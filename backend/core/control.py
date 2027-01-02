import threading


class StopRequested(BaseException):
    """Торговлю остановили. Не Exception, чтобы её не проглотили обработчики ошибок внутри ботов."""


class Stopper:
    """Пауза, которую можно прервать кнопкой «Стоп»."""

    def __init__(self) -> None:
        self._event = threading.Event()

    def stop(self) -> None:
        self._event.set()

    def pause(self, seconds: float = 0) -> None:
        if self._event.wait(max(0.0, seconds)):
            raise StopRequested
