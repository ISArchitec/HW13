from dataclasses import dataclass


@dataclass(frozen=True)
class ClientData:
    port: int
    ip: int
