from abc import ABC, abstractmethod
from typing import Generic, TypeVar

message_t = TypeVar("message_t")


class IMessageStorage(ABC, Generic[message_t]):
    @abstractmethod
    def get_message(self, id: tuple[int, int]) -> message_t:
        """Return a fully loaded item for the requested ID."""
        ...

    @abstractmethod
    def save_message(self, message: message_t) -> None:
        ...
