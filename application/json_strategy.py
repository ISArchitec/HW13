import json

from .i_serialization_strategy import ISerializationStrategy


class JsonSerializationStrategy(ISerializationStrategy):
    def serialize_dict(self, data: dict[str, object]) -> bytes:
        return json.dumps(data, ensure_ascii=False).encode("utf-8")

    def deserialize_dict(self, data: bytes) -> dict[str, object]:
        return json.loads(data.decode("utf-8"))
