from abc import ABC, abstractmethod
from typing import BinaryIO


class ISender(ABC):
    @abstractmethod
    def send(self, data: BinaryIO) -> None:
        ...
