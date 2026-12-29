import io
import queue
import threading
from collections.abc import Callable

from .client_data import ClientData
from .receiver import Receiver
from .sender import Sender


class _Link:
    def __init__(self) -> None:
        self._q: queue.Queue[bytes | None] = queue.Queue()
        self._handler: Callable[[io.BytesIO], None] | None = None
        self._counter = 0
        self._lock = threading.Lock()

    def send(self, data: io.BytesIO) -> int:
        payload = data.read()
        with self._lock:
            self._counter += 1
            number = self._counter
        self._q.put(payload)
        return number

    def set_handler(self, handler: Callable[[io.BytesIO], None]) -> None:
        self._handler = handler

    def start(self) -> None:
        threading.Thread(target=self._pump, daemon=True).start()

    def _pump(self) -> None:
        while True:
            payload = self._q.get()
            if payload is None:
                return
            if self._handler is not None:
                self._handler(io.BytesIO(payload))

    def stop(self) -> None:
        self._q.put(None)


class LoopbackSender(Sender):
    def __init__(self, link: _Link, receiver: Receiver) -> None:
        super().__init__(0, 0)
        self._link = link
        self._receiver = receiver

    def send(self, data: io.BytesIO) -> int:
        return self._link.send(data)

    def init(self, server_id: int) -> Receiver:
        return self._receiver

    def create_chat(self, local_id: int) -> int:
        if not 0 <= local_id <= 0xFFFFFFFF:
            raise ValueError("Local chat ID must fit in 32 bits")
        return local_id


class LoopbackReceiver(Receiver):
    def __init__(self, link: _Link) -> None:
        super().__init__()
        self._link = link
        self._link.set_handler(self._on_data)

    def _on_data(self, data: io.BytesIO) -> None:
        for subscriber in list(self._subscribers):
            subscriber.receive_message(data)

    def run(self) -> None:
        self._link.start()

    def launch(
        self,
        port: int,
        on_connect: Callable[[ClientData], None],
        on_disconnect: Callable[[ClientData], None],
    ) -> None:
        pass

    def stop(self) -> None:
        self._link.stop()
