from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(slots=True)
class Event:
    """
    Evento base da aplicação.

    Todos os eventos publicados pelo EventBus
    devem herdar desta classe.
    """

    name: str

    payload: Any = None

    timestamp: datetime = field(default_factory=datetime.now)


# ==========================================================


@dataclass(slots=True)
class LogEvent(Event):
    """
    Evento de log.
    """

    level: str = "INFO"


# ==========================================================


@dataclass(slots=True)
class ProgressEvent(Event):
    """
    Evento de progresso.
    """

    progress: int = 0


# ==========================================================


@dataclass(slots=True)
class NotificationEvent(Event):
    """
    Evento de notificação.
    """

    kind: str = "info"