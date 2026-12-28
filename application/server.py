from threading import Lock

from .chat import Chat
from .client_data import ClientData
from .i_chat_storage import IChatStorage
from .i_model_subscriber import IModelSubscriber
from .i_message_storage import IMessageStorage
from .i_sender import ISender
from .i_serialization_strategy import ISerializationStrategy
from .receiver import Receiver
from .settings import Settings


class Server:
    def __init__(
        self,
        port: int,
        clients: list[ClientData],
        chat_storage: IChatStorage,
        receiver: Receiver,
        subscriber: IModelSubscriber,
        settings: Settings,
        sender: ISender,
        message_storage: IMessageStorage,
        strategy: ISerializationStrategy,
    ) -> None:
        self._port = port
        self._clients = clients
        self._chat_storage = chat_storage
        self._receiver = receiver
        self._subscriber = subscriber
        self._settings = settings
        self._sender = sender
        self._message_storage = message_storage
        self._strategy = strategy
        self._active_chat: Chat | None = None
        self._running = False
        self._chat_creation_lock = Lock()

    def run(self) -> None:
        if self._running:
            raise RuntimeError("Server is already running")
        chat_ids = self._chat_storage.get_chat_ids()
        self._receiver.subscribe_on_chat_created(self._on_chat_created)
        self._receiver.launch(self._port, self._receive_handshake, self._on_disconnect)
        self._running = True
        self._subscriber.show_chat_ids(chat_ids)

    def stop(self) -> None:
        if self._running:
            self._receiver.stop()
            self._running = False

    def _receive_handshake(self, data: ClientData) -> None:
        if data not in self._clients:
            self._clients.append(data)
            self._subscriber.on_client_connected()

    def _on_disconnect(self, data: ClientData) -> None:
        if data in self._clients:
            self._clients.remove(data)

    def _on_chat_created(self, local_id: int) -> int:
        with self._chat_creation_lock:
            server_id = self._settings.next_chat_counter
            final_id = Chat.create_chat(local_id, server_id)
            self._settings.take_next_chat_counter()
            chat = Chat(
                final_id, self._settings.server_id, [], self._sender,
                self._message_storage, self._strategy, self._settings.user_name, True,
            )
            self._chat_storage.save_chat(chat)
            return final_id

    def show_chat(self, id: int) -> None:
        chat = self._chat_storage.get_chat(id)
        if self._running:
            self._receiver.subscribe(chat)
        self._active_chat = chat

    def send_message(self, text: str) -> None:
        if self._active_chat is None:
            raise RuntimeError("No chat is selected")
        self._active_chat.send_message(text)

    def reset_data(self) -> None:
        with self._chat_creation_lock:
            self._chat_storage.reset_data()
            self._settings.reset()
            self._active_chat = None
