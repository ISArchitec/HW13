from dataclasses import FrozenInstanceError
from datetime import datetime

import pytest

from application import MessageView


@pytest.mark.parametrize(
    ("field", "replacement"),
    (("text", "changed"), ("date", datetime(2026, 1, 2)), ("sender", "Bob")),
)
def test_message_view_field_cannot_be_reassigned(field, replacement):
    message = MessageView(text="hello", date=datetime(2026, 1, 1), sender="Alice")

    with pytest.raises(FrozenInstanceError):
        setattr(message, field, replacement)


@pytest.mark.parametrize("field", ("text", "date", "sender"))
def test_message_view_field_cannot_be_deleted(field):
    message = MessageView(text="hello", date=datetime(2026, 1, 1), sender="Alice")

    with pytest.raises(FrozenInstanceError):
        delattr(message, field)
