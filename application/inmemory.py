from .chat import Chat
from .i_chat_storage import IChatStorage
from .i_message_storage import IMessageStorage
from .message import Message


class InMemoryMessageStorage(IMessageStorage[Message]):
    def __init__(self) -> None:
        self._messages: dict[tuple[int, int], Message] = {}

    def get_message(self, id: tuple[int, int]) -> Message:
        return self._messages[id]

    def save_message(self, message: Message) -> None:
        self._messages[message.id] = message


class InMemoryChatStorage(IChatStorage):
    def __init__(self) -> None:
        self._chats: dict[int, Chat] = {}

    def save_chat(self, chat: Chat) -> None:
        self._chats[chat.id] = chat

    def get_chat_ids(self) -> list[int]:
        return list(self._chats.keys())

    def get_chat(self, id: int) -> Chat:
        return self._chats[id]

    def reset_data(self) -> None:
        self._chats.clear()
