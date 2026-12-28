from __future__ import annotations

from datetime import datetime
from threading import Lock
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from .i_message_storage import IMessageStorage
    from .i_serialization_strategy import ISerializationStrategy


class Message:
    def __init__(
        self, id: int, storage: IMessageStorage, strategy: ISerializationStrategy,
    ) -> None:
        self.id = id
        self._storage = storage
        self._strategy = strategy
        self._text: str | None = None
        self._sent: bool | None = None
        self._sender_name: str | None = None
        self._date: datetime | None = None
        self._loaded = False
        self._load_lock = Lock()

    @classmethod
    def from_fields(
        cls,
        id: int,
        storage: IMessageStorage,
        strategy: ISerializationStrategy,
        *,
        text: str | None,
        sent: bool | None,
        sender_name: str | None,
        date: datetime | None,
    ) -> Message:
        message = cls(id, storage, strategy)
        message._text = text
        message._sent = sent
        message._sender_name = sender_name
        message._date = date
        message._loaded = True
        return message

    def _load(self) -> None:
        if self._loaded:
            return
        with self._load_lock:
            if self._loaded:
                return
            loaded_message = self._storage.get_message(self.id)
            if not loaded_message._loaded:
                raise ValueError("Message storage returned an unloaded message")
            self._text = loaded_message._text
            self._sent = loaded_message._sent
            self._sender_name = loaded_message._sender_name
            self._date = loaded_message._date
            self._loaded = True

    @property
    def text(self) -> str | None:
        self._load()
        return self._text

    @text.setter
    def text(self, value: str | None) -> None:
        self._load()
        with self._load_lock:
            self._text = value

    @property
    def sent(self) -> bool | None:
        self._load()
        return self._sent

    @sent.setter
    def sent(self, value: bool | None) -> None:
        self._load()
        with self._load_lock:
            self._sent = value

    @property
    def sender_name(self) -> str | None:
        self._load()
        return self._sender_name

    @sender_name.setter
    def sender_name(self, value: str | None) -> None:
        self._load()
        with self._load_lock:
            self._sender_name = value

    @property
    def date(self) -> datetime | None:
        self._load()
        return self._date

    @date.setter
    def date(self, value: datetime | None) -> None:
        self._load()
        with self._load_lock:
            self._date = value

    def serialize(self) -> bytes:
        self._load()
        with self._load_lock:
            data: dict[str, object] = {
                "id": self.id,
                "text": self._text,
                "sent": self._sent,
                "sender_name": self._sender_name,
                "date": self._date.isoformat() if self._date is not None else None,
            }
        return self._strategy.serialize_dict(data)

    def create_from_bytes(self, data: bytes) -> None:
        fields = self._strategy.deserialize_dict(data)
        if fields["id"] != self.id:
            raise ValueError("Serialized message ID does not match this message")
        date_value = fields["date"]
        date = datetime.fromisoformat(cast(str, date_value)) if date_value is not None else None
        text = cast(str | None, fields["text"])
        sent = cast(bool | None, fields["sent"])
        sender_name = cast(str | None, fields["sender_name"])

        with self._load_lock:
            self._text = text
            self._sent = sent
            self._sender_name = sender_name
            self._date = date
            self._loaded = True
