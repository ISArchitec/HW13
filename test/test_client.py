from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

from application import Client, ClientData, IModelSubscriber
from application.i_message_storage import IMessageStorage
from application.i_serialization_strategy import ISerializationStrategy
from application.receiver import Receiver
from application.sender import Sender
from application.settings import Settings


@pytest.fixture
def client_case():
    data = ClientData(port=8080, ip=0x7F000001)
    storage = Mock()
    sender = Mock(spec=Sender)
    sender.send.return_value = 1
    sender.create_chat.side_effect = lambda local_id: (0x12345678 << 32) | local_id
    receiver = Mock(spec=Receiver)
    sender.init.return_value = receiver
    settings = Settings(port=8080, server_id=0x87654321, user_name="Alice", next_chat_counter=0x12345678)
    subscriber = Mock(spec=IModelSubscriber)
    message_storage = Mock(spec=IMessageStorage)
    strategy = Mock(spec=ISerializationStrategy)
    client = Client(data, storage, sender, settings, subscriber, message_storage, strategy)
    return SimpleNamespace(
        client=client, data=data, storage=storage, sender=sender, receiver=receiver,
        settings=settings, subscriber=subscriber, message_storage=message_storage,
        strategy=strategy,
    )


def test_connect_initializes_sender_starts_receiver_then_notifies(client_case):
    calls = Mock()
    calls.attach_mock(client_case.sender.init, "init")
    calls.attach_mock(client_case.receiver.run, "run")
    calls.attach_mock(client_case.subscriber.on_client_connected, "notify")

    client_case.client.connect()

    assert calls.mock_calls == [
        call.init(client_case.settings.server_id), call.run(), call.notify(),
    ]


@pytest.mark.parametrize("next_chat_counter", (0, 1, 0xFFFFFFFF))
def test_connect_does_not_pass_next_chat_counter_to_handshake(client_case, next_chat_counter):
    client_case.settings.next_chat_counter = next_chat_counter

    client_case.client.connect()

    client_case.sender.init.assert_called_once_with(client_case.settings.server_id)


def test_connect_rejects_repeated_call(client_case):
    client_case.client.connect()

    with pytest.raises(RuntimeError):
        client_case.client.connect()
    client_case.sender.init.assert_called_once_with(client_case.settings.server_id)


def test_context_returns_client_without_connecting(client_case):
    with client_case.client as client:
        assert client is client_case.client

    client_case.sender.init.assert_not_called()


def test_context_stops_receiver_after_connected_block(client_case):
    with client_case.client:
        client_case.client.connect()
        client_case.receiver.stop.assert_not_called()

    client_case.receiver.stop.assert_called_once_with()


def test_context_stops_receiver_when_block_raises(client_case):
    with pytest.raises(ValueError, match="body failed"):
        with client_case.client:
            client_case.client.connect()
            raise ValueError("body failed")

    client_case.receiver.stop.assert_called_once_with()


def test_context_without_connection_does_not_stop_receiver(client_case):
    with client_case.client:
        pass

    client_case.receiver.stop.assert_not_called()


def test_context_does_not_stop_receiver_when_start_fails(client_case):
    client_case.receiver.run.side_effect = RuntimeError("receiver failed")

    with pytest.raises(RuntimeError, match="receiver failed"):
        with client_case.client:
            client_case.client.connect()

    client_case.receiver.stop.assert_not_called()


def test_context_propagates_stop_failure_and_can_retry(client_case):
    client_case.receiver.stop.side_effect = OSError("stop failed")

    with pytest.raises(OSError, match="stop failed"):
        with client_case.client:
            client_case.client.connect()

    client_case.receiver.stop.side_effect = None
    with client_case.client:
        pass

    assert client_case.receiver.stop.call_count == 2


def test_context_can_connect_again_after_exit(client_case):
    with client_case.client:
        client_case.client.connect()
    with client_case.client:
        client_case.client.connect()

    assert client_case.receiver.stop.call_count == 2
    assert client_case.sender.init.call_count == 2


def test_connect_does_not_notify_when_sender_init_fails(client_case):
    client_case.sender.init.side_effect = OSError("connection failed")

    with pytest.raises(OSError, match="connection failed"):
        client_case.client.connect()
    client_case.subscriber.on_client_connected.assert_not_called()


def test_connect_does_not_start_receiver_when_sender_init_fails(client_case):
    client_case.sender.init.side_effect = OSError("connection failed")

    with pytest.raises(OSError, match="connection failed"):
        client_case.client.connect()

    client_case.receiver.run.assert_not_called()


def test_connect_does_not_notify_when_receiver_run_fails(client_case):
    client_case.receiver.run.side_effect = RuntimeError("receiver failed")

    with pytest.raises(RuntimeError, match="receiver failed"):
        client_case.client.connect()
    client_case.subscriber.on_client_connected.assert_not_called()


def test_create_new_chat_remains_unavailable_when_receiver_start_fails(client_case):
    client_case.receiver.run.side_effect = RuntimeError("receiver failed")

    with pytest.raises(RuntimeError, match="receiver failed"):
        client_case.client.connect()
    with pytest.raises(RuntimeError, match="Client is not connected"):
        client_case.client.create_new_chat()


def test_create_new_chat_requires_connection(client_case):
    with pytest.raises(RuntimeError, match="Client is not connected"):
        client_case.client.create_new_chat()
    client_case.sender.init.assert_not_called()


def test_create_new_chat_allocates_successive_lower_halves(client_case):
    client_case.client.connect()

    assert [client_case.client.create_new_chat() for _ in range(2)] == [
        0x1234567812345678, 0x1234567812345679,
    ]
    assert client_case.sender.create_chat.call_args_list == [call(0x12345678), call(0x12345679)]


def test_create_new_chat_increments_next_chat_counter(client_case):
    client_case.client.connect()

    client_case.client.create_new_chat()
    client_case.client.create_new_chat()

    assert client_case.settings.next_chat_counter == 0x1234567A


def test_create_new_chat_wraps_maximum_to_zero(client_case):
    client_case.settings.next_chat_counter = 0xFFFFFFFF
    client_case.client.connect()

    assert client_case.client.create_new_chat() == 0x12345678FFFFFFFF
    assert client_case.settings.next_chat_counter == 0


def test_create_new_chat_zero_does_not_increment(client_case):
    client_case.settings.next_chat_counter = 0
    client_case.client.connect()

    assert [client_case.client.create_new_chat() for _ in range(2)] == [0x1234567800000000] * 2
    assert client_case.settings.next_chat_counter == 0


def test_create_new_chat_saves_chat_with_final_id(client_case):
    client_case.client.connect()

    final_id = client_case.client.create_new_chat()

    saved_chat = client_case.storage.save_chat.call_args.args[0]
    assert final_id == saved_chat.id == 0x1234567812345678
    assert (saved_chat.server_id, saved_chat.messages) == (client_case.settings.server_id, [])


def test_create_new_chat_passes_settings_name_to_outgoing_messages(client_case):
    client_case.strategy.serialize_dict.return_value = b"wire message"
    client_case.client.connect()
    client_case.client.create_new_chat()
    chat = client_case.storage.save_chat.call_args.args[0]

    chat.send_message("Hello")

    message = client_case.message_storage.save_message.call_args.args[0]
    assert (message.sender_name, message.id[1]) == (client_case.settings.user_name, 1)


def test_create_new_chat_trusts_sender_final_id(client_case):
    final_id = 0x9ABCDEF000000001
    client_case.sender.create_chat.side_effect = None
    client_case.sender.create_chat.return_value = final_id
    client_case.client.connect()

    result = client_case.client.create_new_chat()

    assert result == client_case.storage.save_chat.call_args.args[0].id == final_id


def test_create_new_chat_does_not_save_when_sender_fails(client_case):
    client_case.sender.create_chat.side_effect = OSError("network failed")
    client_case.client.connect()

    with pytest.raises(OSError, match="network failed"):
        client_case.client.create_new_chat()
    client_case.storage.save_chat.assert_not_called()


def test_create_new_chat_propagates_storage_failure_after_reserving_counter(client_case):
    client_case.storage.save_chat.side_effect = OSError("storage failed")
    client_case.client.connect()

    with pytest.raises(OSError, match="storage failed"):
        client_case.client.create_new_chat()
    assert client_case.settings.next_chat_counter == 0x12345679


def test_show_chat_does_not_load_messages_eagerly(client_case):
    class LazyChat:
        id = 7

        @property
        def messages(self):
            raise AssertionError("Messages must remain unloaded")

    client_case.storage.get_chat.return_value = LazyChat()

    client_case.client.show_chat(7)

    client_case.subscriber.show_chat.assert_called_once_with(7, client_case.data.ip, client_case.data.port)
    client_case.subscriber.show_messages.assert_not_called()


def test_show_chat_subscribes_chat_when_connected(client_case):
    chat = Mock(id=7, messages=[])
    client_case.storage.get_chat.return_value = chat
    client_case.client.connect()

    client_case.client.show_chat(7)

    client_case.storage.get_chat.assert_called_once_with(7)
    client_case.receiver.subscribe.assert_called_once_with(chat)


def test_show_chat_does_not_subscribe_before_connection(client_case):
    client_case.storage.get_chat.return_value = Mock(id=7, messages=[])

    client_case.client.show_chat(7)

    client_case.receiver.subscribe.assert_not_called()


def test_send_message_uses_selected_chat(client_case):
    chat = Mock(id=7, messages=[])
    client_case.storage.get_chat.return_value = chat
    client_case.client.show_chat(7)

    client_case.client.send_message("hello")

    chat.send_message.assert_called_once_with("hello")


def test_send_message_without_selected_chat_fails(client_case):
    with pytest.raises(RuntimeError, match="No chat is selected"):
        client_case.client.send_message("hello")


def test_reset_data_clears_storage_before_resetting_counter(client_case):
    original_counter = client_case.settings.next_chat_counter
    counters_seen_by_storage = []

    def clear_storage():
        counters_seen_by_storage.append(client_case.settings.next_chat_counter)

    client_case.storage.reset_data.side_effect = clear_storage

    client_case.client.reset_data()

    assert counters_seen_by_storage == [original_counter]
    assert client_case.settings.next_chat_counter == 1


def test_reset_data_calls_settings_reset(client_case):
    reset = Mock(wraps=client_case.settings.reset)
    client_case.settings.reset = reset

    client_case.client.reset_data()

    reset.assert_called_once_with()


def test_reset_data_preserves_counter_on_storage_failure(client_case):
    client_case.storage.reset_data.side_effect = OSError("storage failed")
    original_counter = client_case.settings.next_chat_counter

    with pytest.raises(OSError, match="storage failed"):
        client_case.client.reset_data()
    assert client_case.settings.next_chat_counter == original_counter


def test_reset_data_deselects_active_chat(client_case):
    chat = Mock(id=7, messages=[])
    client_case.storage.get_chat.return_value = chat
    client_case.client.show_chat(7)

    client_case.client.reset_data()

    with pytest.raises(RuntimeError, match="No chat is selected"):
        client_case.client.send_message("hello")
    chat.send_message.assert_not_called()


def test_reset_data_preserves_active_chat_on_storage_failure(client_case):
    chat = Mock(id=7, messages=[])
    client_case.storage.get_chat.return_value = chat
    client_case.client.show_chat(7)
    client_case.storage.reset_data.side_effect = OSError("storage failed")

    with pytest.raises(OSError, match="storage failed"):
        client_case.client.reset_data()
    client_case.client.send_message("hello")

    chat.send_message.assert_called_once_with("hello")


def test_show_chat_lookup_failure_does_not_select_chat(client_case):
    client_case.storage.get_chat.side_effect = KeyError(7)

    with pytest.raises(KeyError):
        client_case.client.show_chat(7)
    with pytest.raises(RuntimeError, match="No chat is selected"):
        client_case.client.send_message("hello")
