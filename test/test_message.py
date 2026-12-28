import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Barrier, Event
from unittest.mock import Mock

import pytest

from application.i_message_storage import IMessageStorage
from application.i_serialization_strategy import ISerializationStrategy
from application.message import Message


DATE = datetime(2026, 12, 28, 12, 30)


@pytest.fixture
def strategy():
    return Mock(spec=ISerializationStrategy)


def stored_message(storage, strategy):
    return Message.from_fields(
        7, storage, strategy, text="Hello", sent=True, sender_name="Alice", date=DATE,
    )


def test_constructor_does_not_read_message_storage(strategy):
    storage = Mock(spec=IMessageStorage)

    Message(7, storage, strategy)

    storage.get_message.assert_not_called()


def test_first_property_access_loads_all_fields_once(strategy):
    storage = Mock(spec=IMessageStorage)
    storage.get_message.return_value = stored_message(storage, strategy)
    message = Message(7, storage, strategy)

    assert (message.text, message.sent, message.sender_name, message.date) == (
        "Hello", True, "Alice", DATE,
    )
    storage.get_message.assert_called_once_with(7)


def test_loaded_factory_accepts_nullable_fields_without_storage_access(strategy):
    storage = Mock(spec=IMessageStorage)

    message = Message.from_fields(
        7, storage, strategy, text=None, sent=None, sender_name=None, date=None,
    )

    assert (message.text, message.sent, message.sender_name, message.date) == (
        None, None, None, None,
    )
    storage.get_message.assert_not_called()


def test_nullable_fields_from_storage_are_cached(strategy):
    storage = Mock(spec=IMessageStorage)
    storage.get_message.return_value = Message.from_fields(
        7, storage, strategy, text=None, sent=None, sender_name=None, date=None,
    )
    message = Message(7, storage, strategy)

    assert (message.text, message.sent, message.sender_name, message.date) == (
        None, None, None, None,
    )
    storage.get_message.assert_called_once_with(7)


def test_failed_load_can_be_retried(strategy):
    storage = Mock(spec=IMessageStorage)
    storage.get_message.side_effect = [OSError("temporary failure"), stored_message(storage, strategy)]
    message = Message(7, storage, strategy)

    with pytest.raises(OSError, match="temporary failure"):
        _ = message.text

    assert (message.text, storage.get_message.call_count) == ("Hello", 2)


def test_unloaded_storage_result_is_rejected(strategy):
    storage = Mock(spec=IMessageStorage)
    storage.get_message.return_value = Message(7, storage, strategy)
    message = Message(7, storage, strategy)

    with pytest.raises(ValueError, match="unloaded"):
        _ = message.text


@pytest.mark.parametrize(
    ("field", "replacement"),
    (("text", "Updated"), ("sent", False), ("sender_name", "Bob"),
     ("date", datetime(2027, 1, 1))),
)
def test_property_assignment_loads_then_changes_one_field(field, replacement, strategy):
    storage = Mock(spec=IMessageStorage)
    storage.get_message.return_value = stored_message(storage, strategy)
    message = Message(7, storage, strategy)

    setattr(message, field, replacement)

    assert getattr(message, field) == replacement
    storage.get_message.assert_called_once_with(7)


def test_property_assignment_on_loaded_message_does_not_read_storage(strategy):
    storage = Mock(spec=IMessageStorage)
    message = stored_message(storage, strategy)

    message.text = "Updated"

    assert message.text == "Updated"
    storage.get_message.assert_not_called()


def test_property_assignment_preserves_other_loaded_fields(strategy):
    storage = Mock(spec=IMessageStorage)
    storage.get_message.return_value = stored_message(storage, strategy)
    message = Message(7, storage, strategy)

    message.text = "Updated"

    assert (message.sent, message.sender_name, message.date) == (True, "Alice", DATE)
    storage.get_message.assert_called_once_with(7)


def test_concurrent_readers_receive_cached_fields(strategy):
    storage = Mock(spec=IMessageStorage)
    ready = Barrier(3)
    fetch_started = Event()
    release_fetch = Event()

    def fetch(_id):
        fetch_started.set()
        if not release_fetch.wait(timeout=5):
            raise TimeoutError("storage fetch was not released")
        return stored_message(storage, strategy)

    def read(field):
        ready.wait(timeout=5)
        return getattr(message, field)

    storage.get_message.side_effect = fetch
    message = Message(7, storage, strategy)

    with ThreadPoolExecutor(max_workers=2) as pool:
        text_result = pool.submit(read, "text")
        sender_result = pool.submit(read, "sender_name")
        ready.wait(timeout=5)
        if not fetch_started.wait(timeout=5):
            release_fetch.set()
            raise TimeoutError("storage fetch did not start")
        release_fetch.set()

        assert (text_result.result(timeout=5), sender_result.result(timeout=5)) == ("Hello", "Alice")

    storage.get_message.assert_called_once_with(7)


def test_serialize_passes_message_dictionary_to_strategy(strategy):
    storage = Mock(spec=IMessageStorage)
    strategy.serialize_dict.return_value = b"encoded"
    message = stored_message(storage, strategy)

    assert message.serialize() == b"encoded"
    strategy.serialize_dict.assert_called_once_with({
        "id": 7, "text": "Hello", "sent": True, "sender_name": "Alice",
        "date": "2026-12-28T12:30:00",
    })


def test_serialize_loads_message_from_storage_once(strategy):
    storage = Mock(spec=IMessageStorage)
    storage.get_message.return_value = stored_message(storage, strategy)
    message = Message(7, storage, strategy)

    message.serialize()
    message.serialize()

    storage.get_message.assert_called_once_with(7)
    assert strategy.serialize_dict.call_count == 2


def test_serialize_preserves_nullable_fields(strategy):
    storage = Mock(spec=IMessageStorage)
    message = Message.from_fields(
        7, storage, strategy, text=None, sent=None, sender_name=None, date=None,
    )

    message.serialize()

    strategy.serialize_dict.assert_called_once_with({
        "id": 7, "text": None, "sent": None, "sender_name": None, "date": None,
    })
    storage.get_message.assert_not_called()


def test_serialize_does_not_call_strategy_when_storage_fails(strategy):
    storage = Mock(spec=IMessageStorage)
    storage.get_message.side_effect = OSError("storage failed")
    message = Message(7, storage, strategy)

    with pytest.raises(OSError, match="storage failed"):
        message.serialize()

    strategy.serialize_dict.assert_not_called()


def test_create_from_bytes_populates_message_without_storage_read(strategy):
    storage = Mock(spec=IMessageStorage)
    strategy.deserialize_dict.return_value = {
        "id": 7, "text": "Hello", "sent": True, "sender_name": "Alice",
        "date": "2026-12-28T12:30:00",
    }
    message = Message(7, storage, strategy)

    message.create_from_bytes(b"encoded")

    assert (message.text, message.sent, message.sender_name, message.date) == (
        "Hello", True, "Alice", DATE,
    )
    storage.get_message.assert_not_called()


def test_create_from_bytes_passes_exact_bytes_to_strategy(strategy):
    storage = Mock(spec=IMessageStorage)
    strategy.deserialize_dict.return_value = {
        "id": 7, "text": None, "sent": None, "sender_name": None, "date": None,
    }
    message = Message(7, storage, strategy)

    message.create_from_bytes(b"\x00\xff")

    strategy.deserialize_dict.assert_called_once_with(b"\x00\xff")


def test_create_from_bytes_accepts_nullable_fields(strategy):
    storage = Mock(spec=IMessageStorage)
    strategy.deserialize_dict.return_value = {
        "id": 7, "text": None, "sent": None, "sender_name": None, "date": None,
    }
    message = Message(7, storage, strategy)

    message.create_from_bytes(b"encoded")

    assert (message.text, message.sent, message.sender_name, message.date) == (
        None, None, None, None,
    )
    storage.get_message.assert_not_called()


def test_create_from_bytes_rejects_mismatched_id_without_changes(strategy):
    storage = Mock(spec=IMessageStorage)
    strategy.deserialize_dict.return_value = {
        "id": 8, "text": "Other", "sent": False, "sender_name": "Bob",
        "date": "2027-01-01T00:00:00",
    }
    message = stored_message(storage, strategy)

    with pytest.raises(ValueError, match="ID"):
        message.create_from_bytes(b"encoded")

    assert (message.text, message.sent, message.sender_name, message.date) == (
        "Hello", True, "Alice", DATE,
    )


def test_create_from_bytes_rejects_invalid_date_without_changes(strategy):
    storage = Mock(spec=IMessageStorage)
    strategy.deserialize_dict.return_value = {
        "id": 7, "text": "Other", "sent": False, "sender_name": "Bob",
        "date": "not a date",
    }
    message = stored_message(storage, strategy)

    with pytest.raises(ValueError):
        message.create_from_bytes(b"encoded")

    assert (message.text, message.sent, message.sender_name, message.date) == (
        "Hello", True, "Alice", DATE,
    )


def test_create_from_bytes_missing_field_keeps_lazy_message(strategy):
    storage = Mock(spec=IMessageStorage)
    storage.get_message.return_value = stored_message(storage, strategy)
    strategy.deserialize_dict.return_value = {
        "id": 7, "text": "Other", "sent": False, "date": None,
    }
    message = Message(7, storage, strategy)

    with pytest.raises(KeyError, match="sender_name"):
        message.create_from_bytes(b"encoded")

    assert message.text == "Hello"


def test_create_from_bytes_keeps_message_when_strategy_fails(strategy):
    storage = Mock(spec=IMessageStorage)
    strategy.deserialize_dict.side_effect = OSError("decode failed")
    message = stored_message(storage, strategy)

    with pytest.raises(OSError, match="decode failed"):
        message.create_from_bytes(b"encoded")

    assert (message.text, message.sent, message.sender_name, message.date) == (
        "Hello", True, "Alice", DATE,
    )


@pytest.mark.parametrize("date", (DATE, datetime(2026, 12, 28, 12, 30, 1, 123456, timezone.utc), None))
def test_message_round_trip_through_dictionary_strategy(date, strategy):
    storage = Mock(spec=IMessageStorage)
    strategy.serialize_dict.side_effect = lambda data: json.dumps(data).encode("utf-8")
    strategy.deserialize_dict.side_effect = lambda data: json.loads(data.decode("utf-8"))
    source = Message.from_fields(
        7, storage, strategy, text="Привет", sent=False, sender_name="Alice", date=date,
    )
    restored = Message(7, storage, strategy)

    restored.create_from_bytes(source.serialize())

    assert (restored.text, restored.sent, restored.sender_name, restored.date) == (
        "Привет", False, "Alice", date,
    )
    storage.get_message.assert_not_called()
