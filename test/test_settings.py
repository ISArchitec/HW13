import pytest

from application.settings import Settings


@pytest.mark.parametrize("next_chat_counter", (0, 1, 0xFFFFFFFF))
def test_constructor_accepts_valid_next_chat_counter(next_chat_counter):
    settings = Settings(port=8080, server_id=17, user_name="Alice", next_chat_counter=next_chat_counter)

    assert settings.next_chat_counter == next_chat_counter


@pytest.mark.parametrize("next_chat_counter", (0, 1, 0xFFFFFFFF))
def test_assignment_accepts_valid_next_chat_counter(next_chat_counter):
    settings = Settings(port=8080, server_id=17, user_name="Alice", next_chat_counter=7)

    settings.next_chat_counter = next_chat_counter

    assert settings.next_chat_counter == next_chat_counter


@pytest.mark.parametrize("next_chat_counter", (-1, 0x100000000))
def test_constructor_rejects_out_of_range_next_chat_counter(next_chat_counter):
    with pytest.raises(ValueError):
        Settings(port=8080, server_id=17, user_name="Alice", next_chat_counter=next_chat_counter)


@pytest.mark.parametrize("next_chat_counter", (-1, 0x100000000))
def test_assignment_rejects_out_of_range_next_chat_counter_without_changing_value(next_chat_counter):
    settings = Settings(port=8080, server_id=17, user_name="Alice", next_chat_counter=7)

    with pytest.raises(ValueError):
        settings.next_chat_counter = next_chat_counter
    assert settings.next_chat_counter == 7


def test_property_getters_reflect_setter_updates():
    settings = Settings(port=8080, server_id=17, user_name="Alice", next_chat_counter=7)

    settings.port = 9090
    settings.server_id = 18
    settings.user_name = "Bob"

    assert (settings.port, settings.server_id, settings.user_name) == (9090, 18, "Bob")


@pytest.mark.parametrize("next_chat_counter, expected_next", ((1, 2), (7, 8), (0xFFFFFFFF, 0), (0, 0)))
def test_take_next_chat_counter_returns_current_and_advances(next_chat_counter, expected_next):
    settings = Settings(port=8080, server_id=17, user_name="Alice", next_chat_counter=next_chat_counter)

    selected = settings.take_next_chat_counter()

    assert selected == next_chat_counter
    assert settings.next_chat_counter == expected_next


@pytest.mark.parametrize("next_chat_counter", (0, 7, 0xFFFFFFFF))
def test_reset_restores_next_chat_counter_to_one(next_chat_counter):
    settings = Settings(port=8080, server_id=17, user_name="Alice", next_chat_counter=next_chat_counter)

    settings.reset()

    assert settings.next_chat_counter == 1


def test_reset_preserves_connection_settings():
    settings = Settings(port=8080, server_id=17, user_name="Alice", next_chat_counter=7)

    settings.reset()

    assert (settings.port, settings.server_id, settings.user_name) == (8080, 17, "Alice")
