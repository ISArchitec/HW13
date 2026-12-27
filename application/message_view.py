from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class MessageView:
    text: str
    date: datetime
    sender: str
