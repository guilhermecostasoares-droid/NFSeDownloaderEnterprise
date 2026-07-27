"""Gestao de janelas padrao para carregamento e descarga."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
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
    ends_at: datetime | None = None
    status: str = "Disponivel"
    blocked_reason: str = ""
    schedule_id: str = ""
    transport_id: str = ""

    @property
    def key(self) -> str:
        return f"{self.operation}:{self.day.isoformat()}:{self.hour:02d}:00"

    @property
    def label(self) -> str:
        return f"{self.hour:02d}:00 - {self.operation} ({self.status})"

    def to_row(self) -> dict[str, Any]:
        return {
            "JanelaId": self.key,
            "Operacao": self.operation,
            "Dia": self.day.strftime("%d/%m/%Y"),
            "Hora": f"{self.hour:02d}:00",
            "DataHora": self.starts_at.strftime("%d/%m/%Y %H:%M:%S"),
            "FimPrevisto": (self.ends_at or self.starts_at + timedelta(hours=1)).strftime(
                "%d/%m/%Y %H:%M:%S"
            ),
            "Status": self.status,
            "Disponivel": "Sim" if self.status == "Disponivel" else "Nao",
            "Disponivel?": "Sim" if self.status == "Disponivel" else "Nao",
            "Bloqueada": "Sim" if self.status == "Bloqueada" else "Nao",
            "MotivoBloqueio": self.blocked_reason,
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
        return [
            slot
            for slot in self.window_slots(normalized_operation, day, ignore_transport=ignore_transport)
            if slot.status == "Disponivel"
        ]

    def window_slots(
        self,
        operation: str,
        day: date,
        *,
        ignore_transport: dict[str, Any] | None = None,
    ) -> list[WindowSlot]:
        normalized_operation = normalize_operation(operation)
        occupied = self._occupied_slots(normalized_operation, day, ignore_transport)
        windows = self._window_rows(normalized_operation, day)
        if not windows:
            windows = [
                build_window_row(normalized_operation, datetime.combine(day, time(hour=hour)))
                for hour in WINDOW_HOURS
            ]
        slots = [
            self._slot_from_row(row, normalized_operation, occupied)
            for row in windows
        ]
        return sorted(slots, key=lambda slot: slot.starts_at)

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
        normalized_operation = normalize_operation(operation)
        if starts_at.hour not in WINDOW_HOURS or starts_at.minute != 0:
            return False
        for slot in self.window_slots(
            normalized_operation,
            starts_at.date(),
            ignore_transport=ignore_transport,
        ):
            if slot.starts_at == starts_at:
                return slot.status == "Disponivel"
        return False

    def _window_rows(self, operation: str, day: date) -> list[dict[str, Any]]:
        try:
            rows = self._row_provider("Janelas")
        except Exception:
            rows = []
        result = []
        for row in rows:
            if normalize_operation(row.get("TipoOperacao") or row.get("Operacao")) != operation:
                continue
            starts_at = parse_window_datetime(row)
            if starts_at is None or starts_at.date() != day:
                continue
            result.append(row)
        return result

    def _slot_from_row(
        self,
        row: dict[str, Any],
        operation: str,
        occupied: dict[str, tuple[str, str]],
    ) -> WindowSlot:
        starts_at = parse_window_datetime(row) or datetime.combine(date.today(), time(hour=0))
        key = str(row.get("JanelaId") or self._slot_key(operation, starts_at)).strip()
        used_pair = occupied.get(key)
        schedule_id, transport_id = used_pair or ("", "")
        status = window_status(row, starts_at, self._now_provider(), used_pair is not None)
        return WindowSlot(
            operation=operation,
            day=starts_at.date(),
            hour=starts_at.hour,
            starts_at=starts_at,
            ends_at=parse_appsheet_datetime(row.get("FimPrevisto")),
            status=status,
            blocked_reason=str(row.get("MotivoBloqueio") or row.get("Motivo Bloqueio") or ""),
            schedule_id=schedule_id,
            transport_id=transport_id,
        )

    def _occupied_slots(
        self,
        operation: str,
        day: date,
        ignore_transport: dict[str, Any] | None,
    ) -> dict[str, tuple[str, str]]:
        try:
            rows = self._row_provider("Agendamentos")
        except Exception:
            rows = []
        ignored = _transport_identity(ignore_transport or {})
        occupied: dict[str, tuple[str, str]] = {}
        for row in rows:
            if ignored and _transport_identity(row) == ignored:
                continue
            if normalize_operation(row.get("TipoOperacao") or row.get("Tipo Operacao")) != operation:
                continue
            starts_at = parse_appsheet_datetime(
                row.get("InicioPrevisto")
                or row.get("DataAgendada")
                or row.get("DataAgendamento")
                or row.get("DataPrevista")
                or row.get("Data/Hora")
            )
            if starts_at is None or starts_at.date() != day:
                continue
            key = str(row.get("JanelaId") or self._slot_key(operation, starts_at)).strip()
            occupied[key] = (
                str(row.get("AgendamentoId") or "").strip(),
                str(row.get("TransporteId") or "").strip(),
            )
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


def build_window_row(operation: str, starts_at: datetime) -> dict[str, Any]:
    normalized_operation = normalize_operation(operation)
    ends_at = starts_at + timedelta(hours=1)
    return {
        "JanelaId": WindowScheduleService._slot_key(normalized_operation, starts_at),
        "TipoOperacao": normalized_operation,
        "DataHora": starts_at.strftime("%d/%m/%Y %H:%M:%S"),
        "FimPrevisto": ends_at.strftime("%d/%m/%Y %H:%M:%S"),
        "Dia": starts_at.strftime("%d/%m/%Y"),
        "Hora": f"{starts_at.hour:02d}:00",
        "Status": "Disponivel",
        "Disponivel": "Sim",
        "Bloqueada": "Nao",
        "MotivoBloqueio": "",
        "CriadoEm": datetime.now().isoformat(timespec="seconds"),
        "AtualizadoEm": datetime.now().isoformat(timespec="seconds"),
    }


def build_default_window_rows(start_day: date, days: int) -> list[dict[str, Any]]:
    rows = []
    for offset in range(days):
        day = start_day + timedelta(days=offset)
        for hour in WINDOW_HOURS:
            starts_at = datetime.combine(day, time(hour=hour))
            rows.append(build_window_row("Descarga", starts_at))
            rows.append(build_window_row("Carregamento", starts_at))
    return rows


def window_status(row: dict[str, Any], starts_at: datetime, now: datetime, used: bool) -> str:
    blocked = str(
        row.get("Bloqueada")
        or row.get("Bloqueado")
        or row.get("Bloqueio")
        or ""
    ).strip().casefold()
    stored_status = str(row.get("Status") or "").strip()
    if blocked in {"sim", "s", "true", "1", "x"} or stored_status.casefold() == "bloqueada":
        return "Bloqueada"
    if used:
        return "Utilizada"
    if starts_at <= now:
        return "Perdida"
    return "Disponivel"


def _transport_identity(row: dict[str, Any]) -> tuple[str, str] | None:
    for column in ("TransporteId", "_RowNumber", "NumeroTransporte"):
        value = str(row.get(column) or "").strip()
        if value:
            return column, value
    return None
