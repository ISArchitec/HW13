import json

import pytest

from application.settings import Settings
from settings import SettingsLoader


def test_load_reads_settings_from_utf8_json(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(
        json.dumps({"port": 8080, "server_id": 17, "user_name": "Алиса", "next_chat_counter": 7}, ensure_ascii=False),
        encoding="utf-8",
    )

    loaded = SettingsLoader(path).load()

    assert type(loaded) is Settings
    assert (loaded.port, loaded.server_id, loaded.user_name, loaded.next_chat_counter) == (8080, 17, "Алиса", 7)


@pytest.mark.parametrize("next_chat_counter", (0, 0xFFFFFFFF))
def test_load_accepts_counter_boundaries(tmp_path, next_chat_counter):
    path = tmp_path / "settings.json"
    path.write_text(
        json.dumps({"port": 8080, "server_id": 17, "user_name": "Alice", "next_chat_counter": next_chat_counter}),
        encoding="utf-8",
    )

    loaded = SettingsLoader(str(path)).load()

    assert loaded.next_chat_counter == next_chat_counter


@pytest.mark.parametrize("missing_key", ("port", "server_id", "user_name", "next_chat_counter"))
def test_load_requires_each_settings_key(tmp_path, missing_key):
    values = {"port": 8080, "server_id": 17, "user_name": "Alice", "next_chat_counter": 1}
    del values[missing_key]
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(values), encoding="utf-8")

    with pytest.raises(KeyError, match=missing_key):
        SettingsLoader(path).load()


@pytest.mark.parametrize("next_chat_counter", (-1, 0x100000000))
def test_load_rejects_counter_outside_32_bits(tmp_path, next_chat_counter):
    path = tmp_path / "settings.json"
    path.write_text(
        json.dumps({"port": 8080, "server_id": 17, "user_name": "Alice", "next_chat_counter": next_chat_counter}),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="counter"):
        SettingsLoader(path).load()


def test_load_propagates_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        SettingsLoader(tmp_path / "missing.json").load()


def test_load_propagates_invalid_json(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("{", encoding="utf-8")

    with pytest.raises(json.JSONDecodeError):
        SettingsLoader(path).load()
