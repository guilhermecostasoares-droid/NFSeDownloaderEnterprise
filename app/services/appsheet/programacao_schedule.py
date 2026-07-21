"""Agenda da view Programações (calendário AppSheet)."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Callable

from app.services.appsheet.schedule_service import (
    ScheduleEvent,
    parse_appsheet_datetime,
    resolve_color_hex,
)

TABLE_NAME = "Programações"
DEFAULT_DURATION = timedelta(hours=8)


def build_programacao_event(record: dict[str, Any]) -> ScheduleEvent | None:
    start = parse_appsheet_datetime(
        record.get("Data de Carregamento")
        or record.get("Data inicial")
        or record.get("Data prevista")
    )
    if start is None:
        return None

    end = parse_appsheet_datetime(
        record.get("Data de entrega")
        or record.get("Data Final")
        or record.get("Data final")
    )
    if end is None:
        end = start + DEFAULT_DURATION
    elif end.date() == start.date() and end.time() == datetime.min.time():
        # Dia inteiro: ocupa o dia no calendário
        end = datetime.combine(end.date(), datetime.max.time().replace(microsecond=0))
    if end <= start:
        end = start + DEFAULT_DURATION

    title = str(
        record.get("Nome Cliente")
        or record.get("Programação")
        or record.get("Cliente")
        or "Programação"
    ).strip()
    color_name = str(record.get("Color") or record.get("Cor") or "")
    status = str(record.get("Situação") or record.get("Status") or "")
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
        status=status,
        table_name=TABLE_NAME,
        raw=record,
    )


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

    def fetch_day(self, day: date) -> list[ScheduleEvent]:
        events = []
        for row in self._load():
            event = build_programacao_event(row)
            if event and event.start.date() <= day <= event.end.date():
                events.append(event)
        events.sort(key=lambda item: item.start)
        return events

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
