from .user_id import UserId


class Settings:
    def __init__(
        self,
        port: int,
        server_id: UserId,
        user_name: str,
        next_chat_counter: int,
    ) -> None:
        self.port = port
        self.server_id = server_id
        self.user_name = user_name
        self.next_chat_counter = next_chat_counter

    @property
    def port(self) -> int:
        return self._port

    @port.setter
    def port(self, value: int) -> None:
        self._port = value

    @property
    def server_id(self) -> UserId:
        return self._server_id

    @server_id.setter
    def server_id(self, value: UserId) -> None:
        self._server_id = value

    @property
    def user_name(self) -> str:
        return self._user_name

    @user_name.setter
    def user_name(self, value: str) -> None:
        self._user_name = value

    @property
    def next_chat_counter(self) -> int:
        return self._next_chat_counter

    @next_chat_counter.setter
    def next_chat_counter(self, value: int) -> None:
        if not 0 <= value <= 0xFFFFFFFF:
            raise ValueError("Next chat counter must fit in 32 bits")
        self._next_chat_counter = value

    def take_next_chat_counter(self) -> int:
        counter = self.next_chat_counter
        if counter:
            self.next_chat_counter = (counter + 1) & 0xFFFFFFFF
        return counter

    def reset(self) -> None:
        self.next_chat_counter = 1
