from typing import BinaryIO

from .i_sender import ISender
from .receiver import Receiver
from .user_id import UserId


class Sender(ISender):
    def __init__(self, ip: int, port: int) -> None:
        self.ip = ip
        self.port = port

    def send(self, data: BinaryIO) -> int:
        raise NotImplementedError

    def init(self, server_id: UserId) -> Receiver:
        return Receiver()

    def create_chat(self, local_id: int) -> int:
        if not 0 <= local_id <= 0xFFFFFFFF:
            raise ValueError("Local chat ID must fit in 32 bits")
        raise NotImplementedError
