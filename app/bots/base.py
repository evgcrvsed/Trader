import logging
from abc import ABC, abstractmethod

from steam.client import SteamClient


class BaseBot(ABC):
    """Один сценарий. process() делает один проход."""

    name: str

    def __init__(self, steam: SteamClient) -> None:
        self.steam = steam
        self.log = logging.getLogger(self.name)

    @abstractmethod
    def process(self) -> None:
        pass
