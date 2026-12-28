from types import TracebackType

from .chat import Chat
from .client_data import ClientData
from .i_chat_storage import IChatStorage
from .i_message_storage import IMessageStorage
from .i_model_subscriber import IModelSubscriber
from .i_serialization_strategy import ISerializationStrategy
from .receiver import Receiver
from .sender import Sender
from .settings import Settings


class Client:
    def __init__(
        self,
        data: ClientData,
        chat_storage: IChatStorage,
        sender: Sender,
        settings: Settings,
        subscriber: IModelSubscriber,
        message_storage: IMessageStorage,
        strategy: ISerializationStrategy,
    ) -> None:
        self._data = data
        self._chat_storage = chat_storage
        self._sender = sender
        self._receiver: Receiver | None = None
        self._settings = settings
        self._subscriber = subscriber
        self._message_storage = message_storage
        self._strategy = strategy
        self._active_chat: Chat | None = None

    def __enter__(self) -> "Client":
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if self._receiver is not None:
            self._receiver.stop()
            self._receiver = None

    def connect(self) -> None:
        if self._receiver is not None:
            raise RuntimeError("Client is already connected")
        receiver = self._init_handshake()
        receiver.run()
        self._receiver = receiver
        self._subscriber.on_client_connected()

    def _init_handshake(self) -> Receiver:
        return self._sender.init(self._settings.server_id)

    def create_new_chat(self) -> int:
        if self._receiver is None:
            raise RuntimeError("Client is not connected")
        local_id = self._settings.take_next_chat_counter()
        final_id = self._sender.create_chat(local_id)
        chat = Chat(
            final_id, self._settings.server_id, [], self._sender,
            self._message_storage, self._strategy, self._settings.user_name, False,
        )
        self._chat_storage.save_chat(chat)
        return final_id

    def reset_data(self) -> None:
        # По желанию сброс удаляет все чаты и начинает счётчик новых чатов снова с 1.
        self._chat_storage.reset_data()
        self._settings.reset()
        self._active_chat = None

    def show_chat(self, id: int) -> None:
        chat = self._chat_storage.get_chat(id)
        if self._receiver is not None:
            self._receiver.subscribe(chat)
        self._active_chat = chat
        self._subscriber.show_chat(chat.id, self._data.ip, self._data.port)

    def send_message(self, text: str) -> None:
        if self._active_chat is None:
            raise RuntimeError("No chat is selected")
        self._active_chat.send_message(text)
