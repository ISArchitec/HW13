from datetime import datetime, timezone
from io import BytesIO
from threading import Lock
from typing import BinaryIO

from .i_message_storage import IMessageStorage
from .i_receiver_subscriber import IReceiverSubscriber
from .i_sender import ISender
from .i_serialization_strategy import ISerializationStrategy
from .message import Message
from .user_id import UserId


class Chat(IReceiverSubscriber):
    def __init__(
        self,
        id: int,
        server_id: UserId,
        messages: list[Message],
        sender: ISender,
        message_storage: IMessageStorage,
        strategy: ISerializationStrategy,
        user_name: str,
        is_server: bool,
        next_message_number: int = 1,
    ) -> None:
        if next_message_number < 1:
            raise ValueError("Next message number must be positive")
        self.id = id
        self.server_id = server_id
        self.messages = messages
        self._sender = sender
        self._message_storage = message_storage
        self._strategy = strategy
        self._user_name = user_name
        self._is_server = is_server
        self._next_message_number = next_message_number
        self._message_number_lock = Lock()

    @property
    def next_message_number(self) -> int:
        return self._next_message_number

    @staticmethod
    def create_chat(local_id: int, server_id: int) -> int:
        if not 0 <= local_id <= 0xFFFFFFFF:
            raise ValueError("Local chat ID must fit in 32 bits")
        if not 0 <= server_id <= 0xFFFFFFFF:
            raise ValueError("Server chat ID must fit in 32 bits")
        # Старшие 32 бита задаёт счётчик сервера, младшие — локальный ID клиента.
        return (server_id << 32) | local_id

    def send_message(self, text: str) -> None:
        with self._message_number_lock:
            message_number = self._next_message_number
            self._next_message_number += 1
        message = Message.from_fields(
            (self.id, message_number),
            self._message_storage,
            self._strategy,
            text=text,
            sent=True,
            sender_name=self._user_name,
            date=datetime.now(timezone.utc),
        )
        final_number = self._sender.send(BytesIO(message.serialize()))
        with self._message_number_lock:
            if not self._is_server:
                message.id = (self.id, final_number)
                self._next_message_number = max(self._next_message_number, final_number + 1)
            self._message_storage.save_message(message)
            self.messages.append(message)

    def receive_message(self, data: BinaryIO) -> int:
        message = Message.create_from_bytes(data.read(), self._message_storage, self._strategy)
        if message.id[0] != self.id:
            raise ValueError("Message belongs to a different chat")
        with self._message_number_lock:
            number = message.id[1]
            if self._is_server:
                number = max(number, self._next_message_number)
                message.id = (self.id, number)
            elif number < self._next_message_number and any(
                existing.id == message.id for existing in self.messages
            ):
                return number
            self._next_message_number = max(self._next_message_number, number + 1)
            self._message_storage.save_message(message)
            self.messages.append(message)
            return number
