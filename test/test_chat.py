import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from io import BytesIO
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from application.chat import Chat
from application.i_message_storage import IMessageStorage
from application.i_sender import ISender
from application.i_serialization_strategy import ISerializationStrategy
from application.message import Message


@pytest.fixture
def chat_case():
    messages = []
    sender = Mock(spec=ISender)
    sender.send.return_value = 1
    message_storage = Mock(spec=IMessageStorage)
    strategy = Mock(spec=ISerializationStrategy)
    strategy.deserialize_dict.return_value = {
        "id": [7, 9], "text": "Hello", "sent": False, "sender_name": "Alice", "date": None,
    }
    strategy.serialize_dict.return_value = b"wire message"
    chat = Chat(7, 17, messages, sender, message_storage, strategy, "Alice", False)
    return SimpleNamespace(
        chat=chat, messages=messages, sender=sender,
        message_storage=message_storage, strategy=strategy,
    )


@pytest.mark.parametrize(
    "local_id, server_id, expected_id",
    (
        (0, 0, 0),
        (1, 0, 1),
        (0, 1, 1 << 32),
        (0xFFFFFFFF, 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF),
    ),
)
def test_create_chat_combines_local_and_server_id(local_id, server_id, expected_id):
    assert Chat.create_chat(local_id, server_id) == expected_id


@pytest.mark.parametrize("local_id", (-1, 0x100000000))
def test_create_chat_rejects_out_of_range_local_id(local_id):
    with pytest.raises(ValueError, match="Local chat ID"):
        Chat.create_chat(local_id, 3)


@pytest.mark.parametrize("server_id", (-1, 0x100000000))
def test_create_chat_rejects_out_of_range_server_id(server_id):
    with pytest.raises(ValueError, match="Server chat ID"):
        Chat.create_chat(7, server_id)


def test_receive_message_saves_and_appends_decoded_message(chat_case):
    chat_case.chat.receive_message(BytesIO(b"wire message"))

    saved = chat_case.message_storage.save_message.call_args.args[0]
    assert chat_case.messages == [saved]
    assert (saved.id, saved.text, saved.sent, saved.sender_name, saved.date) == (
        (7, 9), "Hello", False, "Alice", None,
    )


def test_receive_message_passes_exact_stream_bytes_to_strategy(chat_case):
    chat_case.chat.receive_message(BytesIO(b"\x00\xff"))

    chat_case.strategy.deserialize_dict.assert_called_once_with(b"\x00\xff")


def test_receive_message_does_not_append_when_storage_fails(chat_case):
    chat_case.message_storage.save_message.side_effect = OSError("storage failed")

    with pytest.raises(OSError, match="storage failed"):
        chat_case.chat.receive_message(BytesIO(b"wire message"))

    assert chat_case.messages == []


def test_receive_message_does_not_save_when_deserialization_fails(chat_case):
    chat_case.strategy.deserialize_dict.side_effect = ValueError("bad message")

    with pytest.raises(ValueError, match="bad message"):
        chat_case.chat.receive_message(BytesIO(b"wire message"))

    chat_case.message_storage.save_message.assert_not_called()


def test_receive_message_does_not_decode_when_stream_read_fails(chat_case):
    stream = Mock()
    stream.read.side_effect = OSError("stream failed")

    with pytest.raises(OSError, match="stream failed"):
        chat_case.chat.receive_message(stream)

    chat_case.strategy.deserialize_dict.assert_not_called()


def test_receive_message_rejects_another_chat_id(chat_case):
    chat_case.strategy.deserialize_dict.return_value["id"] = [8, 9]

    with pytest.raises(ValueError):
        chat_case.chat.receive_message(BytesIO(b"wire message"))

    assert (chat_case.messages, chat_case.message_storage.save_message.call_count) == ([], 0)


def test_send_message_serializes_and_sends_a_message(chat_case):
    chat_case.chat.send_message("Hello")

    sent = chat_case.message_storage.save_message.call_args.args[0]
    assert (sent.id, sent.text, sent.sent, sent.sender_name) == ((7, 1), "Hello", True, "Alice")
    assert chat_case.sender.send.call_args.args[0].read() == b"wire message"


def test_send_message_uses_current_utc_date(chat_case):
    before = datetime.now(timezone.utc)

    chat_case.chat.send_message("Hello")

    after = datetime.now(timezone.utc)
    sent = chat_case.message_storage.save_message.call_args.args[0]
    assert before <= sent.date <= after


def test_send_message_appends_saved_message(chat_case):
    chat_case.chat.send_message("Hello")

    assert chat_case.messages == [chat_case.message_storage.save_message.call_args.args[0]]


def test_client_proposes_restored_number_above_history_maximum(chat_case):
    messages = [
        Message((7, 2), chat_case.message_storage, chat_case.strategy),
        Message((7, 9), chat_case.message_storage, chat_case.strategy),
    ]
    chat = Chat(
        7, 17, messages, chat_case.sender, chat_case.message_storage, chat_case.strategy,
        "Alice", False, next_message_number=15,
    )
    chat_case.sender.send.return_value = 15

    chat.send_message("Hello")

    assert chat_case.strategy.serialize_dict.call_args.args[0]["id"] == [7, 15]
    assert chat.next_message_number == 16


@pytest.mark.parametrize("number", (0, -1))
def test_chat_rejects_nonpositive_next_message_number(chat_case, number):
    with pytest.raises(ValueError):
        Chat(
            7, 17, chat_case.messages, chat_case.sender, chat_case.message_storage, chat_case.strategy,
            "Alice", False, next_message_number=number,
        )


def test_next_message_number_is_read_only(chat_case):
    with pytest.raises(AttributeError):
        chat_case.chat.next_message_number = 42


def test_client_proposes_successive_numbers(chat_case):
    chat_case.sender.send.side_effect = [1, 2]

    chat_case.chat.send_message("First")
    chat_case.chat.send_message("Second")

    assert [call.args[0]["id"] for call in chat_case.strategy.serialize_dict.call_args_list] == [[7, 1], [7, 2]]
    assert [message.id for message in chat_case.messages] == [(7, 1), (7, 2)]


def test_server_own_messages_use_local_numbers(chat_case):
    chat = Chat(7, 17, chat_case.messages, chat_case.sender, chat_case.message_storage, chat_case.strategy, "Alice", True)
    chat_case.sender.send.return_value = 99

    chat.send_message("First")
    chat.send_message("Second")

    assert [message.id for message in chat_case.messages] == [(7, 1), (7, 2)]


def test_client_proposes_next_number_after_receiving_message(chat_case):
    chat_case.chat.receive_message(BytesIO(b"wire message"))
    chat_case.sender.send.return_value = 10

    chat_case.chat.send_message("Hello")

    assert chat_case.strategy.serialize_dict.call_args.args[0]["id"] == [7, 10]


def test_concurrent_client_send_reserves_distinct_proposals(chat_case):
    sending = Barrier(2)
    chat_case.strategy.serialize_dict.side_effect = lambda data: json.dumps(data).encode("utf-8")

    def confirm(data):
        proposal = json.loads(data.read().decode("utf-8"))["id"][1]
        sending.wait(timeout=5)
        return proposal + 100

    chat_case.sender.send.side_effect = confirm
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(chat_case.chat.send_message, "First")
        second = pool.submit(chat_case.chat.send_message, "Second")
        first.result(timeout=5)
        second.result(timeout=5)

    assert sorted(call.args[0]["id"][1] for call in chat_case.strategy.serialize_dict.call_args_list) == [1, 2]
    assert sorted(message.id[1] for message in chat_case.messages) == [101, 102]


def test_client_persists_server_confirmed_number(chat_case):
    chat_case.sender.send.return_value = 42

    chat_case.chat.send_message("Hello")

    assert chat_case.strategy.serialize_dict.call_args.args[0]["id"] == [7, 1]
    assert chat_case.message_storage.save_message.call_args.args[0].id == (7, 42)


def test_client_does_not_reuse_proposal_after_sender_failure(chat_case):
    chat_case.sender.send.side_effect = [OSError("send failed"), 2]

    with pytest.raises(OSError, match="send failed"):
        chat_case.chat.send_message("First")
    chat_case.chat.send_message("Second")

    assert [call.args[0]["id"] for call in chat_case.strategy.serialize_dict.call_args_list] == [[7, 1], [7, 2]]


def test_restored_client_skips_failed_proposal(chat_case):
    chat_case.sender.send.side_effect = [OSError("send failed"), 2]
    with pytest.raises(OSError, match="send failed"):
        chat_case.chat.send_message("First")

    restored = Chat(
        7, 17, chat_case.messages, chat_case.sender, chat_case.message_storage, chat_case.strategy,
        "Alice", False, next_message_number=chat_case.chat.next_message_number,
    )
    restored.send_message("Second")

    assert chat_case.strategy.serialize_dict.call_args.args[0]["id"] == [7, 2]


def test_client_does_not_reuse_confirmed_number_after_storage_failure(chat_case):
    chat_case.sender.send.side_effect = [42, 43]
    chat_case.message_storage.save_message.side_effect = [OSError("storage failed"), None]

    with pytest.raises(OSError, match="storage failed"):
        chat_case.chat.send_message("First")
    chat_case.chat.send_message("Second")

    assert ([call.args[0]["id"] for call in chat_case.strategy.serialize_dict.call_args_list],
            [message.id for message in chat_case.messages]) == ([[7, 1], [7, 43]], [(7, 43)])


def test_client_receive_returns_message_number(chat_case):
    result = chat_case.chat.receive_message(BytesIO(b"wire message"))

    assert result == 9
    assert chat_case.messages[0].id == (7, 9)


def test_client_receive_duplicate_returns_existing_number_once(chat_case):
    first = chat_case.chat.receive_message(BytesIO(b"first"))
    second = chat_case.chat.receive_message(BytesIO(b"duplicate"))

    assert (first, second, [message.id for message in chat_case.messages]) == (9, 9, [(7, 9)])
    chat_case.message_storage.save_message.assert_called_once()


def test_client_receives_late_message_only_once(chat_case):
    chat_case.chat.receive_message(BytesIO(b"first"))
    chat_case.strategy.deserialize_dict.return_value["id"] = [7, 2]

    late = chat_case.chat.receive_message(BytesIO(b"late"))
    duplicate = chat_case.chat.receive_message(BytesIO(b"duplicate"))

    assert (late, duplicate) == (2, 2)
    assert [message.id for message in chat_case.messages] == [(7, 9), (7, 2)]


def test_server_receive_accepts_free_positive_proposal(chat_case):
    chat = Chat(7, 17, chat_case.messages, chat_case.sender, chat_case.message_storage, chat_case.strategy, "Alice", True)

    assigned = chat.receive_message(BytesIO(b"wire message"))

    assert assigned == 9
    assert chat_case.message_storage.save_message.call_args.args[0].id == (7, 9)


def test_server_receive_renumbers_colliding_proposal(chat_case):
    chat = Chat(7, 17, chat_case.messages, chat_case.sender, chat_case.message_storage, chat_case.strategy, "Alice", True)

    first = chat.receive_message(BytesIO(b"first"))
    second = chat.receive_message(BytesIO(b"collision"))

    assert (first, second) == (9, 10)
    assert [message.id for message in chat_case.messages] == [(7, 9), (7, 10)]


@pytest.mark.parametrize("proposal", (1, 2, 10))
def test_server_receive_advances_counter_without_filling_gaps(chat_case, proposal):
    chat_case.messages.extend([
        Message((7, 1), chat_case.message_storage, chat_case.strategy),
        Message((7, 9), chat_case.message_storage, chat_case.strategy),
    ])
    chat_case.strategy.deserialize_dict.return_value["id"] = [7, proposal]
    chat = Chat(
        7, 17, chat_case.messages, chat_case.sender, chat_case.message_storage, chat_case.strategy,
        "Alice", True, next_message_number=10,
    )

    first = chat.receive_message(BytesIO(b"first"))
    second = chat.receive_message(BytesIO(b"second"))

    assert (first, second) == (10, 11)
    assert [message.id for message in chat_case.messages[-2:]] == [(7, 10), (7, 11)]


def test_server_receive_does_not_reuse_number_after_storage_failure(chat_case):
    chat = Chat(7, 17, chat_case.messages, chat_case.sender, chat_case.message_storage, chat_case.strategy, "Alice", True)
    chat_case.message_storage.save_message.side_effect = [OSError("storage failed"), None]

    with pytest.raises(OSError, match="storage failed"):
        chat.receive_message(BytesIO(b"first"))
    assigned = chat.receive_message(BytesIO(b"retry"))

    assert (assigned, [message.id for message in chat_case.messages]) == (10, [(7, 10)])


@pytest.mark.parametrize("proposal", (0, -1))
def test_server_receive_renumbers_nonpositive_proposal(chat_case, proposal):
    chat_case.strategy.deserialize_dict.return_value["id"] = [7, proposal]
    chat = Chat(7, 17, chat_case.messages, chat_case.sender, chat_case.message_storage, chat_case.strategy, "Alice", True)

    assigned = chat.receive_message(BytesIO(b"wire message"))

    assert assigned == 1
    assert chat_case.messages[0].id == (7, 1)


@pytest.mark.parametrize("proposal", (0, -1))
def test_server_receive_nonpositive_proposal_skips_occupied_numbers(chat_case, proposal):
    chat_case.messages.extend([
        Message((7, 1), chat_case.message_storage, chat_case.strategy),
        Message((7, 2), chat_case.message_storage, chat_case.strategy),
    ])
    chat_case.strategy.deserialize_dict.return_value["id"] = [7, proposal]
    chat = Chat(
        7, 17, chat_case.messages, chat_case.sender, chat_case.message_storage, chat_case.strategy,
        "Alice", True, next_message_number=3,
    )

    assigned = chat.receive_message(BytesIO(b"wire message"))

    assert assigned == 3
    assert chat_case.messages[-1].id == (7, 3)


def test_concurrent_server_receive_assigns_distinct_numbers(chat_case):
    chat = Chat(7, 17, chat_case.messages, chat_case.sender, chat_case.message_storage, chat_case.strategy, "Alice", True)
    starting = Barrier(3)

    def receive():
        starting.wait(timeout=5)
        return chat.receive_message(BytesIO(b"wire message"))

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(receive)
        second = pool.submit(receive)
        starting.wait(timeout=5)
        assigned = [first.result(timeout=5), second.result(timeout=5)]

    assert sorted(assigned) == [9, 10]
    assert sorted(message.id[1] for message in chat_case.messages) == [9, 10]


def test_server_own_send_does_not_use_sender_confirmation(chat_case):
    chat = Chat(7, 17, chat_case.messages, chat_case.sender, chat_case.message_storage, chat_case.strategy, "Alice", True)
    chat_case.sender.send.return_value = 99

    chat.send_message("Hello")

    assert chat_case.messages[0].id == (7, 1)


def test_send_message_does_not_save_or_append_when_sender_fails(chat_case):
    chat_case.sender.send.side_effect = OSError("send failed")

    with pytest.raises(OSError, match="send failed"):
        chat_case.chat.send_message("Hello")

    assert (chat_case.message_storage.save_message.call_count, chat_case.messages) == (0, [])


def test_send_message_does_not_append_when_storage_fails(chat_case):
    chat_case.message_storage.save_message.side_effect = OSError("storage failed")

    with pytest.raises(OSError, match="storage failed"):
        chat_case.chat.send_message("Hello")

    assert chat_case.messages == []


def test_send_message_does_not_send_when_serialization_fails(chat_case):
    chat_case.strategy.serialize_dict.side_effect = ValueError("encode failed")

    with pytest.raises(ValueError, match="encode failed"):
        chat_case.chat.send_message("Hello")

    chat_case.sender.send.assert_not_called()
