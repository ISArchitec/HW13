from abc import ABC, abstractmethod
from typing import BinaryIO


class IReceiverSubscriber(ABC):
    @abstractmethod
    def receive_message(self, data: BinaryIO) -> None:
        ...
