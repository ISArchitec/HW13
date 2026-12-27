from abc import ABC, abstractmethod

from .message_view import MessageView


class IModelSubscriber(ABC):
    @abstractmethod
    def on_client_connected(self) -> None:
        ...

    @abstractmethod
    def show_chat_ids(self, chat_ids: list[int]) -> None:
        ...

    @abstractmethod
    def show_chat(self, id: int, ip: int, port: int) -> None:
        ...

    @abstractmethod
    def show_messages(self, messages: list[MessageView]) -> None:
        ...
