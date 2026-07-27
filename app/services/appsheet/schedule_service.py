"""Modelo e utilitários da agenda Terminal (Carregamentos / Descargas)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any

from app.services.appsheet.appsheet_client import AppSheetClient

DEFAULT_DURATION = timedelta(hours=1)
FETCH_LIMIT = 5000

SLASH_DATE_RE = re.compile(
    r"^(\d{1,2})/(\d{1,2})/(\d{4})(?:\s+(\d{1,2}:\d{2}(?::\d{2})?))?$"
)

DURATION_TEXT_RE = re.compile(
    r"^(?:(\d+)\s*(?:d|dia|dias)\s*)?(?:(\d{1,2}):(\d{2})(?::(\d{2}))?)?$",
    re.IGNORECASE,
)


@dataclass(slots=True, frozen=True)
class ScheduleSource:
    table: str
    title: str
    start_field: str
    fallback_start_field: str
    duration_seconds_field: str
    duration_text_field: str
    color_field: str
    status_field: str
    label_field: str
    date_fields: tuple[str, ...]
    operation_type: str = ""


@dataclass(slots=True)
class ScheduleEvent:
    record_id: str
    title: str
    start: datetime
    end: datetime
    color_name: str
    color_hex: str
    status: str
    table_name: str
    raw: dict[str, Any]


SCHEDULE_SOURCES: tuple[ScheduleSource, ...] = (
    ScheduleSource(
        table="Agendamentos",
        title="Agenda",
        start_field="InicioPrevisto",
        fallback_start_field="DataAgendada",
        duration_seconds_field="",
        duration_text_field="",
        color_field="",
        status_field="Status",
        label_field="NumeroTransporte",
        date_fields=("InicioPrevisto", "DataAgendada"),
    ),
)


COLOR_MAP: dict[str, str] = {
    "carregamento": "#2563eb",
    "descarga": "#16a34a",
    "laranja": "#f59e0b",
    "orange": "#f59e0b",
    "verde claro": "#22c55e",
    "verde escuro": "#15803d",
    "verde fluorescente": "#4ade80",
    "green": "#22c55e",
    "amarelo": "#eab308",
    "yellow": "#eab308",
    "vermelho": "#ef4444",
    "red": "#ef4444",
    "rosa escuro": "#c026d3",
    "rosa claro": "#f472b6",
    "rosa": "#ec4899",
    "azul claro": "#3b82f6",
    "azul escuro": "#1d4ed8",
    "blue": "#3b82f6",
    "branco": "#e2e8f0",
    "white": "#e2e8f0",
    "preto": "#334155",
    "black": "#334155",
    "cinza": "#94a3b8",
    "gray": "#94a3b8",
}


# Cores da agenda definidas pelo status (carga e descarga).
STATUS_COLOR_MAP: dict[str, str] = {
    # Em processo → azul
    "carregando": "#3b82f6",
    "descarregando": "#3b82f6",
    "motorista no terminal": "#eab308",
    # Disponíveis / aprovados → verde
    "disponível para carregamento": "#22c55e",
    "disponivel para carregamento": "#22c55e",
    "disponível para descarga": "#22c55e",
    "disponivel para descarga": "#22c55e",
    "aprovado": "#22c55e",
    # Aguardando motorista → amarelo
    "aguardando motorista": "#eab308",
    # Outros aguardando (mais específicos primeiro via longest-match)
    "aguardando devolução simbólica": "#c026d3",
    "aguardando devolucao simbolica": "#c026d3",
    "aguardando marcação física": "#eab308",
    "aguardando marcacao fisica": "#eab308",
    "separada fisicamente": "#eab308",
    "aguardando definição": "#f59e0b",
    "aguardando definicao": "#f59e0b",
    "aguardando agendamento": "#eab308",
    "aguardando aprovação": "#f59e0b",
    "aguardando aprovacao": "#f59e0b",
    "aguardando registro": "#ef4444",
    "aguardando": "#f59e0b",
    "pendente de separação": "#ef4444",
    "pendente de separacao": "#ef4444",
    "separação parcial": "#f97316",
    "separacao parcial": "#f97316",
    "separado aguardando expedição": "#eab308",
    "separado aguardando expedicao": "#eab308",
    "expedição parcial": "#3b82f6",
    "expedicao parcial": "#3b82f6",
    "expedido": "#22c55e",
    "sem quantidade solicitada": "#94a3b8",
    # Finalizados → cinza
    "expedição finalizada": "#94a3b8",
    "expedicao finalizada": "#94a3b8",
    "descarga finalizada": "#94a3b8",
    "carregamento finalizado": "#94a3b8",
    "liberado": "#94a3b8",
    "coleta finalizada": "#94a3b8",
}


def normalize_color_name(value: str) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip().lower())


def _resolve_status_color_hex(status: str) -> str | None:
    status_key = normalize_color_name(status)
    if not status_key:
        return None
    # Prioriza o status mais específico (ex.: "aguardando motorista" > "aguardando")
    matches = [
        (key, hex_value)
        for key, hex_value in STATUS_COLOR_MAP.items()
        if key in status_key
    ]
    if not matches:
        return None
    matches.sort(key=lambda item: len(item[0]), reverse=True)
    return matches[0][1]


def resolve_color_hex(color_name: str, status: str = "") -> str:
    """Resolve cor do evento: status primeiro; Cor/StatusCor só como fallback."""
    status_hex = _resolve_status_color_hex(status)
    if status_hex:
        return status_hex

    normalized = normalize_color_name(color_name)
    if normalized in COLOR_MAP:
        return COLOR_MAP[normalized]

    for token in normalized.split():
        if token in COLOR_MAP:
            return COLOR_MAP[token]

    return "#3b82f6"


def _resolve_month_day(part_a: int, part_b: int) -> tuple[int, int]:
    """Resolve dia/mês em datas com barra.

    Google Sheets do Terminal usa locale pt-BR → DD/MM/YYYY.
    Quando o segundo número é > 12 (ex.: 06/30), interpreta como MM/DD (legado US).
    """
    if part_a > 12 and part_b <= 12:
        # 19/08 → dia 19, mês 8
        return part_b, part_a
    if part_b > 12 and part_a <= 12:
        # 06/30 → mês 6, dia 30 (só válido como MM/DD)
        return part_a, part_b
    if part_a > 12 and part_b > 12:
        raise ValueError("Data inválida")
    # Ambíguo (ambos ≤ 12): padrão Sheets pt-BR → DD/MM
    return part_b, part_a


def parse_appsheet_datetime(value: Any) -> datetime | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date) and not isinstance(value, datetime):
        return datetime.combine(value, datetime.min.time())

    text = str(value).strip()
    if not text:
        return None

    # ISO / Sheets serial-friendly
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(text.replace("Z", ""), fmt)
        except ValueError:
            pass

    slash_match = SLASH_DATE_RE.match(text)
    if slash_match:
        part_a = int(slash_match.group(1))
        part_b = int(slash_match.group(2))
        year = int(slash_match.group(3))
        time_text = slash_match.group(4)
        try:
            month, day = _resolve_month_day(part_a, part_b)
            parsed = datetime(year, month, day)
        except ValueError:
            parsed = None
        if parsed is not None and time_text:
            for fmt in ("%H:%M:%S", "%H:%M"):
                try:
                    parsed_time = datetime.strptime(time_text, fmt).time()
                    return datetime.combine(parsed.date(), parsed_time)
                except ValueError:
                    continue
        if parsed is not None:
            return parsed

    if " " in text:
        date_part, time_part = text.split(" ", 1)
        # AM/PM US style leftover
        time_clean = time_part.strip()
        parsed_date = parse_appsheet_datetime(date_part)
        if parsed_date is None:
            return None
        for fmt in ("%H:%M:%S", "%H:%M", "%I:%M:%S %p", "%I:%M %p"):
            try:
                parsed_time = datetime.strptime(time_clean, fmt).time()
                return datetime.combine(parsed_date.date(), parsed_time)
            except ValueError:
                continue
        return parsed_date
    return None


def parse_duration(
    seconds_value: Any,
    text_value: Any,
    *,
    default: timedelta = DEFAULT_DURATION,
) -> timedelta:
    if seconds_value not in (None, ""):
        try:
            seconds = int(float(seconds_value))
            if seconds > 0:
                return timedelta(seconds=seconds)
        except (TypeError, ValueError):
            pass

    text = str(text_value or "").strip()
    if text and ":" in text:
        parts = text.split(":")
        try:
            if len(parts) == 3:
                hours, minutes, secs = (int(parts[0]), int(parts[1]), int(parts[2]))
            elif len(parts) == 2:
                hours, minutes, secs = (int(parts[0]), int(parts[1]), 0)
            else:
                hours = minutes = secs = 0
            total = hours * 3600 + minutes * 60 + secs
            if total > 0:
                return timedelta(seconds=total)
        except ValueError:
            pass

    return default


def record_matches_day(record: dict[str, Any], fields: tuple[str, ...], day: date) -> bool:
    for field in fields:
        parsed = parse_appsheet_datetime(record.get(field))
        if parsed and parsed.date() == day:
            return True
    return False


def _parse_time_only(value: Any) -> time | None:
    text = str(value or "").strip()
    if not text:
        return None
    # Se vier datetime completo, aproveita a hora
    full = parse_appsheet_datetime(text)
    if full is not None and (full.hour or full.minute or full.second):
        return full.time()
    for fmt in ("%H:%M:%S", "%H:%M", "%I:%M:%S %p", "%I:%M %p", "%Hh%M"):
        try:
            return datetime.strptime(text, fmt).time()
        except ValueError:
            continue
    return None


def _combine_date_and_time(date_value: Any, time_value: Any) -> datetime | None:
    date_part = parse_appsheet_datetime(date_value)
    if date_part is None:
        return None
    time_part = _parse_time_only(time_value)
    if time_part is None:
        return date_part
    return datetime.combine(date_part.date(), time_part)


def _event_title(record: dict[str, Any], source: ScheduleSource) -> str:
    parts: list[str] = []
    operation = str(record.get("TipoOperacao") or "").strip()
    if operation:
        parts.append(operation)
    for column in (
        source.label_field,
        "NumeroTransporte",
        "Clientes",
        "Cliente",
        "Destino",
        "Cavalo",
        "Transporte",
        "Tipo da carreta",
        "Tipo conjunto",
        "Transportadora",
    ):
        if column in {"Cliente", "Clientes"} and record.get("TipoOperacao"):
            continue
        value = str(
            record.get(f"__display__{column}", record.get(column)) or ""
        ).strip()
        if value and value not in parts:
            parts.append(value)
        if len(parts) >= 4:
            break
    if not parts:
        return "Sem título"
    return " - ".join(parts)


def build_schedule_event(record: dict[str, Any], source: ScheduleSource) -> ScheduleEvent | None:
    start = parse_appsheet_datetime(record.get(source.start_field))
    if start is None:
        start = parse_appsheet_datetime(record.get(source.fallback_start_field))
    if start is None and source.table == "Agendamentos":
        start = parse_appsheet_datetime(record.get("Data/Hora"))
    if start is None and source.table == "Descarga":
        date_only = parse_appsheet_datetime(record.get("CampoLivre1"))
        time_source = parse_appsheet_datetime(
            record.get("Data/Hora") or record.get("Hora Chegada") or record.get("Horário")
        )
        if date_only and time_source:
            start = datetime.combine(date_only.date(), time_source.time())
        elif date_only:
            start = date_only
    if start is None:
        return None

    # Se a data veio sem horário (00:00), tenta Horário / Hora Chegada / Início
    if start.hour == 0 and start.minute == 0 and start.second == 0:
        for time_field in (
            "Horário",
            "Hora Chegada",
            "Início Carregamento",
            "Liberação Transporte",
            "Data/Hora",
        ):
            combined = _combine_date_and_time(start, record.get(time_field))
            if combined is not None and (
                combined.hour or combined.minute or combined.second
            ):
                start = combined
                break

    duration = parse_duration(
        record.get(source.duration_seconds_field),
        record.get(source.duration_text_field),
    )
    end = start + duration
    explicit_end = parse_appsheet_datetime(record.get("FimPrevisto"))
    if explicit_end is not None:
        end = explicit_end
    if end <= start:
        end = start + DEFAULT_DURATION

    color_name = str(record.get(source.color_field) or record.get("TipoOperacao") or "")
    status = str(
        record.get(source.status_field)
        or record.get("Status")
        or record.get("Status do transporte")
        or ""
    )
    title = _event_title(record, source)
    record_id = str(
        record.get("TransporteId")
        or record.get("_Id")
        or record.get("Row Id")
        or record.get("Row ID")
        or record.get("Transporte")
        or title
    )

    return ScheduleEvent(
        record_id=record_id,
        title=title,
        start=start,
        end=end,
        color_name=color_name,
        color_hex=resolve_color_hex(color_name, status),
        status=status,
        table_name=str(record.get("__event_table_name") or source.table),
        raw=record,
    )


class ScheduleService:
    def __init__(self, client: AppSheetClient | None = None, *, row_provider=None):
        self.client = client
        self.row_provider = row_provider
        self._cache: dict[str, list[dict[str, Any]]] = {}

    def fetch_day_events(self, source: ScheduleSource, day: date) -> list[ScheduleEvent]:
        rows = self._load_rows(source)
        events: list[ScheduleEvent] = []
        for row in rows:
            if not record_matches_day(row, source.date_fields, day):
                continue
            event = build_schedule_event(row, source)
            if event and event.start.date() == day:
                events.append(event)
        events.sort(key=lambda item: item.start)
        return events

    def fetch_week_events(self, source: ScheduleSource, week_start: date) -> dict[date, list[ScheduleEvent]]:
        rows = self._load_rows(source)
        buckets: dict[date, list[ScheduleEvent]] = {
            week_start + timedelta(days=offset): [] for offset in range(7)
        }
        week_end = week_start + timedelta(days=6)
        for row in rows:
            event = build_schedule_event(row, source)
            if event is None:
                continue
            event_day = event.start.date()
            if week_start <= event_day <= week_end:
                buckets[event_day].append(event)
        for day_events in buckets.values():
            day_events.sort(key=lambda item: item.start)
        return buckets

    def fetch_month_events(
        self,
        source: ScheduleSource,
        month_start: date,
    ) -> dict[date, list[ScheduleEvent]]:
        """Eventos do mês civil (month_start deve ser o dia 1)."""
        if month_start.day != 1:
            month_start = month_start.replace(day=1)
        if month_start.month == 12:
            next_month = date(month_start.year + 1, 1, 1)
        else:
            next_month = date(month_start.year, month_start.month + 1, 1)
        month_end = next_month - timedelta(days=1)

        rows = self._load_rows(source)
        buckets: dict[date, list[ScheduleEvent]] = {}
        for row in rows:
            event = build_schedule_event(row, source)
            if event is None:
                continue
            event_day = event.start.date()
            if month_start <= event_day <= month_end:
                buckets.setdefault(event_day, []).append(event)
        for day_events in buckets.values():
            day_events.sort(key=lambda item: item.start)
        return buckets

    def _load_rows(self, source: ScheduleSource) -> list[dict[str, Any]]:
        if source.table in self._cache:
            return self._filter_operation(self._cache[source.table], source)

        if callable(self.row_provider):
            rows = list(self.row_provider(source.table) or [])
            transport_by_id = self._transport_index() if source.table == "Agendamentos" else {}
            if source.table == "Agendamentos":
                # Data/Hora é virtual no AppSheet: App formula = [Data prevista]
                normalized = []
                for row in rows:
                    item = dict(row)
                    transport = transport_by_id.get(str(item.get("TransporteId") or "").strip())
                    if transport:
                        merged = dict(transport)
                        merged.update(item)
                        merged["__event_table_name"] = "Transportes"
                        item = merged
                    if not item.get("InicioPrevisto") and item.get("DataAgendamento"):
                        item["InicioPrevisto"] = item.get("DataAgendamento")
                    if not item.get("Data/Hora") and item.get("Data prevista"):
                        item["Data/Hora"] = item.get("Data prevista")
                    if not item.get("Data Agendamento") and item.get("Data prevista"):
                        # Fallback quando a planilha só preenche a data prevista
                        item["Data Agendamento"] = item.get("Data prevista")
                    normalized.append(item)
                rows = normalized
            elif source.table == "Descarga":
                from app.services.appsheet.virtual_columns import enrich_descarga_rows

                rows = enrich_descarga_rows(rows, row_provider=self.row_provider)
            self._cache[source.table] = rows
            return self._filter_operation(rows, source)

        if self.client is None:
            return []

        quoted_table = self._quote_table(source.table)
        selector = (
            f"Top(OrderBy(Filter({quoted_table}, TRUE), [_RowNumber], FALSE), {FETCH_LIMIT})"
        )
        rows = self.client.find(source.table, selector=selector)
        self._cache[source.table] = rows
        return self._filter_operation(rows, source)

    def _transport_index(self) -> dict[str, dict[str, Any]]:
        if not callable(self.row_provider):
            return {}
        rows = list(self.row_provider("Transportes") or [])
        result: dict[str, dict[str, Any]] = {}
        for row in rows:
            key = str(row.get("TransporteId") or "").strip()
            if key:
                result[key] = dict(row)
        return result

    @staticmethod
    def _filter_operation(rows: list[dict[str, Any]], source: ScheduleSource):
        if not source.operation_type:
            return rows
        expected = source.operation_type.casefold()
        return [
            row
            for row in rows
            if str(row.get("TipoOperacao") or "").strip().casefold() == expected
        ]

    def clear_cache(self) -> None:
        self._cache.clear()

    @staticmethod
    def _quote_table(table_name: str) -> str:
        return f'"{table_name}"' if " " in table_name else table_name
