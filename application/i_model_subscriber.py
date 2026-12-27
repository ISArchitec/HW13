from abc import ABC, abstractmethod

from .message_view import MessageView


class IModelSubscriber(ABC):
    @abstractmethod
    def onClientConnected(self) -> None:
        ...

    @abstractmethod
    def showChatIds(self, chat_ids: list[int]) -> None:
        ...

    @abstractmethod
    def showChat(self, id: int, ip: int, port: int) -> None:
        ...

    @abstractmethod
    def showMessages(self, messages: list[MessageView]) -> None:
        ...
