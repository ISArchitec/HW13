from collections.abc import Callable

from .client_data import ClientData
from .i_receiver_subscriber import IReceiverSubscriber


class Receiver:
    def __init__(self) -> None:
        self._subscribers: list[IReceiverSubscriber] = []
        self._on_chat_created: Callable[[int], int] | None = None

    def run(self) -> None:
        raise NotImplementedError

    def launch(
        self,
        port: int,
        on_connect: Callable[[ClientData], None],
        on_disconnect: Callable[[ClientData], None],
    ) -> None:
        raise NotImplementedError

    def stop(self) -> None:
        raise NotImplementedError

    def subscribe(self, subscriber: IReceiverSubscriber) -> None:
        if not any(existing is subscriber for existing in self._subscribers):
            self._subscribers.append(subscriber)

    def subscribe_on_chat_created(self, callback: Callable[[int], int]) -> None:
        self._on_chat_created = callback
