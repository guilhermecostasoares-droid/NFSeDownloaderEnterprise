"""Agenda da view Programações (calendário AppSheet)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Any

from app.services.appsheet.schedule_service import (
    ScheduleEvent,
    parse_appsheet_datetime,
    resolve_color_hex,
)
from app.services.appsheet.window_schedule_service import WINDOW_HOURS

TABLE_NAME = "Programações"
DEFAULT_DURATION = timedelta(hours=8)
NO_WINDOW_LANE = "Sem janela"
KANBAN_STATUS_ORDER = (
    "Pendente de separação",
    "Separação parcial",
    "Separado aguardando expedição",
    "Expedição parcial",
    "Expedido",
    "Sem quantidade solicitada",
)


def cliente_label(record: dict[str, Any]) -> str:
    raw = str(record.get("Cliente") or "").strip()
    if raw and " - " in str(record.get("Nome Cliente") or ""):
        # Nome Cliente costuma ser "CLIENTE - data à data"; usa só o cliente.
        nome = str(record.get("Nome Cliente") or "").strip()
        head = nome.split(" - ", 1)[0].strip()
        if head:
            return head
    if raw:
        # Cliente pode ser lista EnumList / Ref
        first = raw.split(",")[0].strip().strip('"')
        if first:
            return first
    nome = str(record.get("Nome Cliente") or "").strip()
    if " - " in nome:
        return nome.split(" - ", 1)[0].strip() or nome
    return nome or "Cliente"


def format_programacao_dates(start: date, end: date) -> str:
    if start == end:
        return start.strftime("%d/%m/%Y")
    return f"{start.strftime('%d/%m/%Y')} → {end.strftime('%d/%m/%Y')}"


def programacao_span_days(start: date, end: date) -> int:
    return max(1, (end - start).days + 1)


def build_programacao_event(record: dict[str, Any]) -> ScheduleEvent | None:
    start = parse_appsheet_datetime(
        record.get("Data de Carregamento")
        or record.get("Data inicial")
        or record.get("Data prevista")
    )
    if start is None:
        return None
    start = datetime.combine(start.date(), datetime.min.time())

    end = parse_appsheet_datetime(
        record.get("Data de entrega")
        or record.get("Data Final")
        or record.get("Data final")
    )
    if end is not None:
        end = datetime.combine(end.date(), datetime.max.time().replace(microsecond=0))
    if end is None:
        end = datetime.combine(start.date(), datetime.max.time().replace(microsecond=0))
    elif end.date() == start.date() and end.time() == datetime.min.time():
        # Dia inteiro: ocupa o dia no calendário
        end = datetime.combine(end.date(), datetime.max.time().replace(microsecond=0))
    if end <= start:
        end = datetime.combine(start.date(), datetime.max.time().replace(microsecond=0))

    client = cliente_label(record)
    date_label = format_programacao_dates(start.date(), end.date())
    title = f"{client} · {date_label}"
    color_name = str(
        record.get("Color")
        or record.get("Cor")
        or record.get("Cor Execução")
        or ""
    )
    status = str(
        record.get("Status Execução")
        or record.get("Situação")
        or record.get("Status")
        or ""
    ).strip()
    if not color_name and status.lower().startswith("final"):
        color_name = "verde claro"
    record_id = str(
        record.get("_Id")
        or record.get("Chave")
        or record.get("Row Id")
        or record.get("Row ID")
        or title
    )
    return ScheduleEvent(
        record_id=record_id,
        title=title,
        start=start,
        end=end,
        color_name=color_name,
        color_hex=resolve_color_hex(color_name, status),
        status=status or "Sem status",
        table_name=TABLE_NAME,
        raw=record,
    )


def resolve_janela_lane(record: dict[str, Any]) -> str:
    """Deriva a faixa de recurso (janela/hora) a partir da programação ou vínculos."""
    for key in ("JanelaId", "Janela", "Baia", "Doca"):
        value = str(record.get(key) or "").strip()
        if value:
            return value
    for key in ("Hora", "DataHora", "DataPrevista", "DataAgendamento"):
        parsed = parse_appsheet_datetime(record.get(key))
        if parsed is not None and parsed.hour in WINDOW_HOURS:
            return f"{parsed.hour:02d}:00"
    return NO_WINDOW_LANE


def group_events_by_status(events: list[ScheduleEvent]) -> dict[str, list[ScheduleEvent]]:
    buckets: dict[str, list[ScheduleEvent]] = {name: [] for name in KANBAN_STATUS_ORDER}
    other: dict[str, list[ScheduleEvent]] = {}
    for event in events:
        status = (event.status or "Sem status").strip() or "Sem status"
        if status in buckets:
            buckets[status].append(event)
        else:
            other.setdefault(status, []).append(event)
    for status, items in sorted(other.items(), key=lambda pair: pair[0].casefold()):
        buckets[status] = items
    return {key: value for key, value in buckets.items() if value}


def group_events_by_resource(
    events: list[ScheduleEvent],
    *,
    days: list[date],
) -> dict[str, dict[date, list[ScheduleEvent]]]:
    """Grade recurso × dia. Eventos multi-dia aparecem em cada dia do intervalo."""
    lanes: dict[str, dict[date, list[ScheduleEvent]]] = {
        f"{hour:02d}:00": {day: [] for day in days} for hour in WINDOW_HOURS
    }
    lanes[NO_WINDOW_LANE] = {day: [] for day in days}
    day_set = set(days)
    for event in events:
        lane = resolve_janela_lane(event.raw)
        if lane not in lanes:
            lanes[lane] = {day: [] for day in days}
        cursor = event.start.date()
        last = event.end.date()
        while cursor <= last:
            if cursor in day_set:
                lanes.setdefault(lane, {day: [] for day in days})
                lanes[lane].setdefault(cursor, []).append(event)
            cursor += timedelta(days=1)
    # Mantém faixas horárias na ordem + Sem janela no fim + extras
    ordered: dict[str, dict[date, list[ScheduleEvent]]] = {}
    for hour in WINDOW_HOURS:
        key = f"{hour:02d}:00"
        ordered[key] = lanes.get(key, {day: [] for day in days})
    for key, value in lanes.items():
        if key in ordered or key == NO_WINDOW_LANE:
            continue
        ordered[key] = value
    ordered[NO_WINDOW_LANE] = lanes.get(NO_WINDOW_LANE, {day: [] for day in days})
    return ordered


def cliente_values(record: dict[str, Any]) -> list[str]:
    """Lista de clientes da programação (suporta EnumList)."""
    raw = record.get("Cliente")
    values: list[str] = []
    if isinstance(raw, (list, tuple, set)):
        values = [str(item).strip().strip('"') for item in raw if str(item).strip()]
    elif raw not in (None, ""):
        text = str(raw).strip().strip('"')
        values = [part.strip().strip('"') for part in text.replace(";", ",").split(",")]
        values = [part for part in values if part]
    if values:
        # Dedup case-insensitive preservando ordem de aparição
        seen: set[str] = set()
        ordered: list[str] = []
        for value in values:
            key = value.casefold()
            if key in seen:
                continue
            seen.add(key)
            ordered.append(value)
        return ordered
    label = cliente_label(record)
    return [label] if label and label != "Cliente" else []


def collect_clientes(events: list[ScheduleEvent]) -> list[str]:
    seen: set[str] = set()
    clients: list[str] = []
    for event in events:
        for value in cliente_values(event.raw):
            key = value.casefold()
            if key in seen:
                continue
            seen.add(key)
            clients.append(value)
    clients.sort(key=lambda item: item.casefold())
    return clients


def event_matches_cliente(event: ScheduleEvent, cliente: str | None) -> bool:
    needle = str(cliente or "").strip()
    if not needle:
        return True
    needle_key = needle.casefold()
    for value in cliente_values(event.raw):
        if value.casefold() == needle_key:
            return True
    # Fallback: compara rótulo exibido
    return cliente_label(event.raw).casefold() == needle_key


def filter_events_by_cliente(
    events: list[ScheduleEvent],
    cliente: str | None,
) -> list[ScheduleEvent]:
    if not str(cliente or "").strip():
        return list(events)
    return [event for event in events if event_matches_cliente(event, cliente)]


def filter_day_buckets_by_cliente(
    events_by_day: dict[date, list[ScheduleEvent]],
    cliente: str | None,
) -> dict[date, list[ScheduleEvent]]:
    if not str(cliente or "").strip():
        return {
            day: list(items) for day, items in events_by_day.items()
        }
    return {
        day: [event for event in items if event_matches_cliente(event, cliente)]
        for day, items in events_by_day.items()
    }


def bucket_events_by_days(
    events: list[ScheduleEvent],
    days: list[date],
) -> dict[date, list[ScheduleEvent]]:
    buckets: dict[date, list[ScheduleEvent]] = {day: [] for day in days}
    day_set = set(days)
    for event in events:
        cursor = event.start.date()
        last = event.end.date()
        while cursor <= last:
            if cursor in day_set:
                buckets[cursor].append(event)
            cursor += timedelta(days=1)
    for day_events in buckets.values():
        day_events.sort(key=lambda item: item.start)
    return buckets


class ProgramacaoScheduleService:
    def __init__(self, row_provider: Callable[[str], list[dict[str, Any]]]):
        self.row_provider = row_provider
        self._rows: list[dict[str, Any]] | None = None

    def _load(self) -> list[dict[str, Any]]:
        if self._rows is None:
            from app.services.appsheet.virtual_columns import enrich_programacao_rows

            raw = list(self.row_provider(TABLE_NAME) or [])
            self._rows = enrich_programacao_rows(raw, row_provider=self.row_provider)
        return self._rows

    def fetch_range(self, start: date, end: date) -> list[ScheduleEvent]:
        """Eventos únicos que intersectam o intervalo [start, end]."""
        events: list[ScheduleEvent] = []
        seen: set[str] = set()
        for row in self._load():
            event = build_programacao_event(row)
            if event is None:
                continue
            if event.end.date() < start or event.start.date() > end:
                continue
            if event.record_id in seen:
                continue
            seen.add(event.record_id)
            events.append(event)
        events.sort(key=lambda item: (item.start, item.title.casefold()))
        return events

    def fetch_day(self, day: date) -> list[ScheduleEvent]:
        return self.fetch_range(day, day)

    def fetch_week(self, week_start: date) -> dict[date, list[ScheduleEvent]]:
        week_end = week_start + timedelta(days=6)
        buckets: dict[date, list[ScheduleEvent]] = {
            week_start + timedelta(days=offset): [] for offset in range(7)
        }
        for row in self._load():
            event = build_programacao_event(row)
            if event is None:
                continue
            # Evento multi-dia: aparece em cada dia do intervalo ∩ semana
            cursor = max(event.start.date(), week_start)
            last = min(event.end.date(), week_end)
            while cursor <= last:
                buckets[cursor].append(event)
                cursor += timedelta(days=1)
        for day_events in buckets.values():
            day_events.sort(key=lambda item: item.start)
        return buckets

    def fetch_month(self, month_start: date) -> dict[date, list[ScheduleEvent]]:
        if month_start.day != 1:
            month_start = month_start.replace(day=1)
        if month_start.month == 12:
            next_month = date(month_start.year + 1, 1, 1)
        else:
            next_month = date(month_start.year, month_start.month + 1, 1)
        month_end = next_month - timedelta(days=1)
        buckets: dict[date, list[ScheduleEvent]] = {}
        for row in self._load():
            event = build_programacao_event(row)
            if event is None:
                continue
            cursor = max(event.start.date(), month_start)
            last = min(event.end.date(), month_end)
            while cursor <= last:
                buckets.setdefault(cursor, []).append(event)
                cursor += timedelta(days=1)
        for day_events in buckets.values():
            day_events.sort(key=lambda item: item.start)
        return buckets
