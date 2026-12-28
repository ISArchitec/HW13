from abc import ABC, abstractmethod

from .message import Message


class IMessageStorage(ABC):
    @abstractmethod
    def get_message(self, id: int) -> Message:
        """Return a fully loaded Message created with Message.from_fields()."""
        ...

    @abstractmethod
    def save_message(self, message: Message) -> None:
        ...
