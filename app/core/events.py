from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

EXPEDIRE_SAP_RECEIPT_REQUESTED = "expedire.sap.receipt.requested"
EXPEDIRE_SAP_EXPEDITION_REQUESTED = "expedire.sap.expedition.requested"
EXPEDIRE_SAP_BLOCK_REQUESTED = "expedire.sap.block.requested"
EXPEDIRE_SAP_CONSULT_REQUESTED = "expedire.sap.consult.requested"
EXPEDIRE_SAP_DISCHARGE_VEHICLE_RESOLVED = "expedire.sap.discharge_vehicle.resolved"
EXPEDIRE_DISCHARGE_SCHEDULE_WINDOW_REQUESTED = "expedire.discharge.schedule_window.requested"
EXPEDIRE_DISCHARGE_ANOTHER_INVOICE_REQUESTED = "expedire.discharge.another_invoice.requested"
EXPEDIRE_TERMINAL_ROWS_ADDED = "expedire.terminal.rows.added"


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


@dataclass(slots=True)
class SapTerminalOperationEvent(Event):
    """Evento de integracao Expedire -> SAP Terminais."""

    operation: str = ""
