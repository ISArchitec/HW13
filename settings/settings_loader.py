import json
from pathlib import Path

from application.settings import Settings
from application.user_id import UserId


class SettingsLoader:
    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)

    def load(self) -> Settings:
        with self._path.open(encoding="utf-8") as settings_file:
            data = json.load(settings_file)
        return Settings(
            port=data["port"],
            server_id=UserId(data["server_id"]),
            user_name=data["user_name"],
            next_chat_counter=data["next_chat_counter"],
        )
