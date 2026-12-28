from types import SimpleNamespace
from unittest.mock import ANY, Mock, call

import pytest

from application.client_data import ClientData
from application.i_chat_storage import IChatStorage
from application.i_message_storage import IMessageStorage
from application.i_model_subscriber import IModelSubscriber
from application.i_sender import ISender
from application.i_serialization_strategy import ISerializationStrategy
from application.receiver import Receiver
from application.server import Server
from application.settings import Settings


@pytest.fixture
def server_case():
    clients = []
    storage = Mock(spec=IChatStorage)
    receiver = Mock(spec=Receiver)
    subscriber = Mock(spec=IModelSubscriber)
    settings = Settings(port=8080, server_id=17, user_name="Alice", next_chat_counter=3)
    sender = Mock(spec=ISender)
    message_storage = Mock(spec=IMessageStorage)
    strategy = Mock(spec=ISerializationStrategy)
    server = Server(
        port=8080, clients=clients, chat_storage=storage, receiver=receiver,
        subscriber=subscriber, settings=settings, sender=sender, message_storage=message_storage,
        strategy=strategy,
    )
    return SimpleNamespace(
        server=server, clients=clients, storage=storage, receiver=receiver,
        subscriber=subscriber, settings=settings, sender=sender, message_storage=message_storage,
        strategy=strategy,
    )


def test_run_subscribes_for_chat_creation_then_launches_and_shows_chat_ids(server_case):
    server_case.storage.get_chat_ids.return_value = [7, 9]
    calls = Mock()
    calls.attach_mock(server_case.storage.get_chat_ids, "get_chat_ids")
    calls.attach_mock(server_case.receiver.subscribe_on_chat_created, "subscribe_on_chat_created")
    calls.attach_mock(server_case.receiver.launch, "launch")
    calls.attach_mock(server_case.subscriber.show_chat_ids, "show_chat_ids")

    server_case.server.run()

    assert calls.mock_calls == [
        call.get_chat_ids(), call.subscribe_on_chat_created(ANY),
        call.launch(8080, ANY, ANY),
        call.show_chat_ids([7, 9]),
    ]
    server_case.receiver.run.assert_not_called()


def test_launch_connect_callback_adds_client_and_notifies(server_case):
    client = ClientData(port=9000, ip=0x7F000001)
    server_case.server.run()

    server_case.receiver.launch.call_args.args[1](client)

    assert server_case.clients == [client]
    server_case.subscriber.on_client_connected.assert_called_once_with()


def test_launch_connect_callback_ignores_duplicate_client(server_case):
    client = ClientData(port=9000, ip=0x7F000001)
    server_case.server.run()
    on_connect = server_case.receiver.launch.call_args.args[1]

    on_connect(client)
    on_connect(client)

    assert server_case.clients == [client]
    server_case.subscriber.on_client_connected.assert_called_once_with()


def test_launch_disconnect_callback_removes_client(server_case):
    client = ClientData(port=9000, ip=0x7F000001)
    server_case.clients.append(client)
    server_case.server.run()

    server_case.receiver.launch.call_args.args[2](client)

    assert server_case.clients == []


def test_launch_disconnect_callback_ignores_unknown_client(server_case):
    client = ClientData(port=9000, ip=0x7F000001)
    server_case.server.run()

    server_case.receiver.launch.call_args.args[2](client)

    assert server_case.clients == []


def test_registered_chat_callback_saves_chat_with_server_counter(server_case):
    server_case.server.run()
    on_chat_created = server_case.receiver.subscribe_on_chat_created.call_args.args[0]

    final_id = on_chat_created(0xABC)

    assert final_id == (3 << 32) | 0xABC
    assert server_case.storage.save_chat.call_args.args[0].id == final_id


def test_registered_chat_callback_saves_complete_chat(server_case):
    server_case.server.run()
    on_chat_created = server_case.receiver.subscribe_on_chat_created.call_args.args[0]

    on_chat_created(0xABC)

    saved_chat = server_case.storage.save_chat.call_args.args[0]
    assert (saved_chat.id, saved_chat.server_id, saved_chat.messages) == (
        (3 << 32) | 0xABC, 17, [],
    )
    server_case.storage.save_chat.assert_called_once_with(saved_chat)


def test_registered_chat_passes_settings_name_to_outgoing_messages(server_case):
    server_case.strategy.serialize_dict.return_value = b"wire message"
    server_case.server.run()
    on_chat_created = server_case.receiver.subscribe_on_chat_created.call_args.args[0]
    on_chat_created(7)
    chat = server_case.storage.save_chat.call_args.args[0]

    chat.send_message("Hello")

    message = server_case.message_storage.save_message.call_args.args[0]
    assert (message.sender_name, message.id[1]) == (server_case.settings.user_name, 1)


def test_registered_chat_callback_advances_server_counter(server_case):
    server_case.server.run()
    on_chat_created = server_case.receiver.subscribe_on_chat_created.call_args.args[0]

    on_chat_created(7)

    assert server_case.settings.next_chat_counter == 4


@pytest.mark.parametrize(
    "server_counter, expected_id, next_counter",
    (
        (0, 7, 0),
        (1, (1 << 32) | 7, 2),
        (0xFFFFFFFF, (0xFFFFFFFF << 32) | 7, 0),
    ),
)
def test_registered_chat_callback_handles_server_counter_boundary(
    server_case, server_counter, expected_id, next_counter,
):
    server_case.settings.next_chat_counter = server_counter
    server_case.server.run()
    on_chat_created = server_case.receiver.subscribe_on_chat_created.call_args.args[0]

    final_id = on_chat_created(7)

    assert final_id == expected_id
    assert server_case.settings.next_chat_counter == next_counter


def test_registered_chat_callback_propagates_storage_failure_after_counter_advance(server_case):
    server_case.storage.save_chat.side_effect = OSError("storage failed")
    server_case.server.run()
    on_chat_created = server_case.receiver.subscribe_on_chat_created.call_args.args[0]

    with pytest.raises(OSError, match="storage failed"):
        on_chat_created(7)
    assert server_case.settings.next_chat_counter == 4


@pytest.mark.parametrize("local_id", (-1, 0x100000000))
def test_registered_chat_callback_rejects_invalid_local_id_without_counter_advance(server_case, local_id):
    server_case.server.run()
    on_chat_created = server_case.receiver.subscribe_on_chat_created.call_args.args[0]

    with pytest.raises(ValueError, match="Local chat ID"):
        on_chat_created(local_id)
    assert server_case.settings.next_chat_counter == 3


def test_registered_chat_callback_does_not_save_invalid_local_id(server_case):
    server_case.server.run()
    on_chat_created = server_case.receiver.subscribe_on_chat_created.call_args.args[0]

    with pytest.raises(ValueError, match="Local chat ID"):
        on_chat_created(-1)
    server_case.storage.save_chat.assert_not_called()


def test_run_rejects_repeated_start(server_case):
    server_case.server.run()

    with pytest.raises(RuntimeError, match="already running"):
        server_case.server.run()
    server_case.receiver.launch.assert_called_once()


def test_run_does_not_start_receiver_when_storage_fails(server_case):
    server_case.storage.get_chat_ids.side_effect = OSError("storage failed")

    with pytest.raises(OSError, match="storage failed"):
        server_case.server.run()
    server_case.receiver.launch.assert_not_called()


def test_run_does_not_launch_when_chat_subscription_fails(server_case):
    server_case.receiver.subscribe_on_chat_created.side_effect = OSError("subscription failed")

    with pytest.raises(OSError, match="subscription failed"):
        server_case.server.run()
    server_case.receiver.launch.assert_not_called()


def test_run_does_not_notify_when_receiver_fails(server_case):
    server_case.receiver.launch.side_effect = OSError("receiver failed")

    with pytest.raises(OSError, match="receiver failed"):
        server_case.server.run()
    server_case.subscriber.show_chat_ids.assert_not_called()


def test_run_can_retry_after_receiver_failure(server_case):
    server_case.receiver.launch.side_effect = OSError("receiver failed")
    with pytest.raises(OSError, match="receiver failed"):
        server_case.server.run()
    server_case.receiver.launch.side_effect = None

    server_case.server.run()

    assert server_case.receiver.launch.call_count == 2


def test_run_keeps_started_state_when_notification_fails(server_case):
    server_case.subscriber.show_chat_ids.side_effect = OSError("notification failed")

    with pytest.raises(OSError, match="notification failed"):
        server_case.server.run()
    with pytest.raises(RuntimeError, match="already running"):
        server_case.server.run()


def test_stop_stops_running_receiver_once(server_case):
    server_case.server.run()

    server_case.server.stop()
    server_case.server.stop()

    server_case.receiver.stop.assert_called_once_with()


def test_stop_without_run_does_not_stop_receiver(server_case):
    server_case.server.stop()

    server_case.receiver.stop.assert_not_called()


def test_run_can_start_again_after_stop(server_case):
    server_case.server.run()
    server_case.server.stop()

    server_case.server.run()

    assert server_case.receiver.launch.call_count == 2


def test_stop_failure_keeps_running_state_for_retry(server_case):
    server_case.server.run()
    server_case.receiver.stop.side_effect = OSError("stop failed")

    with pytest.raises(OSError, match="stop failed"):
        server_case.server.stop()
    server_case.receiver.stop.side_effect = None
    server_case.server.stop()

    assert server_case.receiver.stop.call_count == 2


def test_show_chat_selects_stored_chat_before_run(server_case):
    chat = Mock(id=7)
    server_case.storage.get_chat.return_value = chat

    server_case.server.show_chat(7)

    server_case.storage.get_chat.assert_called_once_with(7)
    server_case.receiver.subscribe.assert_not_called()


def test_show_chat_subscribes_selected_chat_when_running(server_case):
    chat = Mock(id=7)
    server_case.storage.get_chat.return_value = chat
    server_case.server.run()

    server_case.server.show_chat(7)

    server_case.storage.get_chat.assert_called_once_with(7)
    server_case.receiver.subscribe.assert_called_once_with(chat)


def test_show_chat_lookup_failure_does_not_subscribe(server_case):
    server_case.storage.get_chat.side_effect = KeyError(7)
    server_case.server.run()

    with pytest.raises(KeyError):
        server_case.server.show_chat(7)
    server_case.receiver.subscribe.assert_not_called()


def test_send_message_uses_selected_chat(server_case):
    chat = Mock(id=7)
    server_case.storage.get_chat.return_value = chat
    server_case.server.show_chat(7)

    server_case.server.send_message("hello")

    chat.send_message.assert_called_once_with("hello")


def test_send_message_requires_selected_chat(server_case):
    with pytest.raises(RuntimeError, match="No chat is selected"):
        server_case.server.send_message("hello")


def test_reset_data_clears_storage_and_selected_chat(server_case):
    server_case.storage.get_chat.return_value = Mock(id=7)
    server_case.server.show_chat(7)

    server_case.server.reset_data()

    server_case.storage.reset_data.assert_called_once_with()
    with pytest.raises(RuntimeError, match="No chat is selected"):
        server_case.server.send_message("hello")


def test_reset_data_resets_server_chat_counter_after_storage_succeeds(server_case):
    server_case.settings.next_chat_counter = 0xFFFFFFFF

    server_case.server.reset_data()

    assert server_case.settings.next_chat_counter == 1


def test_reset_data_preserves_selected_chat_when_storage_fails(server_case):
    chat = Mock(id=7)
    server_case.storage.get_chat.return_value = chat
    server_case.server.show_chat(7)
    server_case.storage.reset_data.side_effect = OSError("storage failed")

    with pytest.raises(OSError, match="storage failed"):
        server_case.server.reset_data()
    server_case.server.send_message("hello")

    chat.send_message.assert_called_once_with("hello")


def test_reset_data_preserves_server_chat_counter_when_storage_fails(server_case):
    server_case.storage.reset_data.side_effect = OSError("storage failed")

    with pytest.raises(OSError, match="storage failed"):
        server_case.server.reset_data()
    assert server_case.settings.next_chat_counter == 3
