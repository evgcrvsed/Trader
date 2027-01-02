import threading


class StopRequested(BaseException):
    """Торговлю остановили. Не Exception, чтобы её не проглотили обработчики ошибок внутри ботов."""


class Stopper:
    """Пауза, которую можно прервать кнопкой «Стоп»."""

    def __init__(self) -> None:
        self._event = threading.Event()

    @property
    def is_stopped(self) -> bool:
        return self._event.is_set()

    def stop(self) -> None:
        self._event.set()

    def wait(self, seconds: float) -> bool:
        """Ждёт, но ничего не прерывает. True — остановили."""
        return self._event.wait(max(0.0, seconds))

    def pause(self, seconds: float = 0) -> None:
        if self.wait(seconds):
            raise StopRequested
