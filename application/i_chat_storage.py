from abc import ABC, abstractmethod

from .chat import Chat


class IChatStorage(ABC):
    @abstractmethod
    def save_chat(self, chat: Chat) -> None:
        # На сервере старшие 32 бита ID назначаются до сохранения, младшие задаёт клиент в запросе.
        # Клиент сохраняет уже полученный полный ID.
        ...

    @abstractmethod
    def get_chat_ids(self) -> list[int]:
        ...

    @abstractmethod
    def get_chat(self, id: int) -> Chat:
        ...

    @abstractmethod
    def reset_data(self) -> None:
        ...
