from abc import ABC, abstractmethod


class ISerializationStrategy(ABC):
    @abstractmethod
    def serialize_dict(self, data: dict[str, object]) -> bytes:
        ...

    @abstractmethod
    def deserialize_dict(self, data: bytes) -> dict[str, object]:
        ...
