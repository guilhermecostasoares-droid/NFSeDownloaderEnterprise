"""Gestao de janelas padrao para carregamento e descarga."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Any

from app.services.appsheet.schedule_service import parse_appsheet_datetime

WINDOW_START_HOUR = 7
WINDOW_END_HOUR = 17
WINDOW_HOURS = tuple(range(WINDOW_START_HOUR, WINDOW_END_HOUR + 1))


@dataclass(slots=True, frozen=True)
class WindowSlot:
    operation: str
    day: date
    hour: int
    starts_at: datetime

    @property
    def key(self) -> str:
        return f"{self.operation}:{self.day.isoformat()}:{self.hour:02d}:00"

    @property
    def label(self) -> str:
        return f"{self.hour:02d}:00 - {self.operation}"

    def to_row(self) -> dict[str, Any]:
        return {
            "JanelaId": self.key,
            "Operacao": self.operation,
            "Dia": self.day.strftime("%d/%m/%Y"),
            "Hora": f"{self.hour:02d}:00",
            "DataHora": self.starts_at.strftime("%d/%m/%Y %H:%M:%S"),
            "Disponivel?": "Sim",
            "Label": self.label,
        }


class WindowScheduleService:
    """Calcula janelas disponiveis sem depender de uma tabela sincronizada."""

    def __init__(
        self,
        row_provider: Callable[[str], list[dict[str, Any]]],
        *,
        now_provider: Callable[[], datetime] | None = None,
    ):
        self._row_provider = row_provider
        self._now_provider = now_provider or datetime.now

    def available_slots(
        self,
        operation: str,
        day: date,
        *,
        ignore_transport: dict[str, Any] | None = None,
    ) -> list[WindowSlot]:
        normalized_operation = normalize_operation(operation)
        occupied = self._occupied_slots(normalized_operation, day, ignore_transport)
        now = self._now_provider()
        slots: list[WindowSlot] = []
        for hour in WINDOW_HOURS:
            starts_at = datetime.combine(day, time(hour=hour))
            if starts_at <= now:
                continue
            key = self._slot_key(normalized_operation, starts_at)
            if key in occupied:
                continue
            slots.append(WindowSlot(normalized_operation, day, hour, starts_at))
        return slots

    def available_slot_rows(
        self,
        operation: str,
        day: date,
        *,
        ignore_transport: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        return [
            slot.to_row()
            for slot in self.available_slots(
                operation,
                day,
                ignore_transport=ignore_transport,
            )
        ]

    def is_available(
        self,
        operation: str,
        starts_at: datetime,
        *,
        ignore_transport: dict[str, Any] | None = None,
    ) -> bool:
        if starts_at <= self._now_provider():
            return False
        normalized_operation = normalize_operation(operation)
        if starts_at.hour not in WINDOW_HOURS or starts_at.minute != 0:
            return False
        occupied = self._occupied_slots(normalized_operation, starts_at.date(), ignore_transport)
        return self._slot_key(normalized_operation, starts_at) not in occupied

    def _occupied_slots(
        self,
        operation: str,
        day: date,
        ignore_transport: dict[str, Any] | None,
    ) -> set[str]:
        try:
            rows = self._row_provider("Transportes")
        except Exception:
            rows = []
        ignored = _transport_identity(ignore_transport or {})
        occupied: set[str] = set()
        for row in rows:
            if ignored and _transport_identity(row) == ignored:
                continue
            if normalize_operation(row.get("TipoOperacao") or row.get("Tipo Operacao")) != operation:
                continue
            starts_at = parse_appsheet_datetime(
                row.get("DataAgendamento") or row.get("DataPrevista") or row.get("Data/Hora")
            )
            if starts_at is None or starts_at.date() != day:
                continue
            occupied.add(self._slot_key(operation, starts_at))
        return occupied

    @staticmethod
    def _slot_key(operation: str, starts_at: datetime) -> str:
        return f"{operation}:{starts_at.date().isoformat()}:{starts_at.hour:02d}:00"


def normalize_operation(value: Any) -> str:
    text = str(value or "").strip().casefold()
    if text.startswith("desc"):
        return "Descarga"
    return "Carregamento"


def parse_window_datetime(row: dict[str, Any]) -> datetime | None:
    value = (
        row.get("DataHora")
        or row.get("Data / Hora")
        or row.get("Data/Hora")
        or " ".join(
            part
            for part in (str(row.get("Dia") or "").strip(), str(row.get("Hora") or "").strip())
            if part
        )
    )
    return parse_appsheet_datetime(value)


def _transport_identity(row: dict[str, Any]) -> tuple[str, str] | None:
    for column in ("TransporteId", "_RowNumber", "NumeroTransporte"):
        value = str(row.get(column) or "").strip()
        if value:
            return column, value
    return None
