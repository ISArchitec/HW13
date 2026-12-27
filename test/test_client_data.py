from dataclasses import FrozenInstanceError

import pytest

from application import ClientData


@pytest.mark.parametrize(("field", "replacement"), (("port", 9090), ("ip", 0x7F000002)))
def test_client_data_field_cannot_be_reassigned(field, replacement):
    client = ClientData(port=8080, ip=0x7F000001)

    with pytest.raises(FrozenInstanceError):
        setattr(client, field, replacement)


@pytest.mark.parametrize("field", ("port", "ip"))
def test_client_data_field_cannot_be_deleted(field):
    client = ClientData(port=8080, ip=0x7F000001)

    with pytest.raises(FrozenInstanceError):
        delattr(client, field)
