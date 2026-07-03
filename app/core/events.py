from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(slots=True)
class Event:
    """
    Evento base.
    """

    name: str

    payload: Any = None

    timestamp: datetime = datetime.now()


# ----------------------------------------------------------


@dataclass(slots=True)
class LogEvent(Event):

    level: str = "INFO"


# ----------------------------------------------------------


@dataclass(slots=True)
class ProgressEvent(Event):

    progress: int = 0


# ----------------------------------------------------------


@dataclass(slots=True)
class NotificationEvent(Event):

    kind: str = "info"