from .chat import Chat
from .client import Client
from .client_data import ClientData
from .i_model_subscriber import IModelSubscriber
from .inmemory import InMemoryChatStorage, InMemoryMessageStorage
from .json_strategy import JsonSerializationStrategy
from .loopback import LoopbackReceiver, LoopbackSender, _Link
from .server import Server
from .settings import Settings


class ChatSession:
    def __init__(self, subscriber: IModelSubscriber, port: int = 8080, user_name: str = "User") -> None:
        strategy = JsonSerializationStrategy()
        message_storage = InMemoryMessageStorage()
        chat_storage = InMemoryChatStorage()
        settings = Settings(port=port, server_id=1, user_name=user_name, next_chat_counter=1)

        client_link = _Link()
        server_link = _Link()

        client_receiver = LoopbackReceiver(server_link)
        server_receiver = LoopbackReceiver(client_link)

        client_sender = LoopbackSender(client_link, client_receiver)
        server_sender = LoopbackSender(server_link, server_receiver)

        client_data = ClientData(port=port, ip=0x7F000001)

        self.client = Client(client_data, chat_storage, client_sender, settings, subscriber,
                             message_storage, strategy)
        self.server = Server(port, [], chat_storage, server_receiver, subscriber, settings,
                             server_sender, message_storage, strategy)
        self._subscriber = subscriber

    def start_server(self) -> None:
        self.server.run()

    def stop_server(self) -> None:
        self.server.stop()

    def connect_client(self) -> None:
        self.client.connect()

    def close_client(self) -> None:
        self.client.__exit__(None, None, None)

    def set_user_name(self, name: str) -> None:
        self.client._settings.user_name = name
        self.server._settings.user_name = name

    def create_chat(self) -> int:
        return self.client.create_new_chat()

    def show_chat(self, chat_id: int) -> None:
        self.client.show_chat(chat_id)

    def send_message(self, text: str) -> None:
        self.client.send_message(text)

    @property
    def active_chat(self) -> Chat | None:
        return self.client._active_chat
