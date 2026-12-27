from abc import ABC, abstractmethod

from .message import Message


class IMessageStorage(ABC):
    @abstractmethod
    def get_message(self, id: int) -> Message:
        ...

    @abstractmethod
    def save_message(self, message: Message) -> None:
        ...
