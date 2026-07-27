from __future__ import annotations

from app.services.appsheet.schedule_service import SCHEDULE_SOURCES, ScheduleService


def _dedupe_rows(rows: list[dict]) -> list[dict]:
    seen: set[str] = set()
    result: list[dict] = []
    for row in rows:
        key = str(
            row.get("NotaFiscalId")
            or row.get("TransporteId")
            or row.get("ColetaId")
            or row.get("Row Id")
            or row.get("Chave")
            or row.get("Lote")
            or row.get("Lotes")
            or id(row)
        )
        if key in seen:
            continue
        seen.add(key)
        result.append(row)
    return result


class TerminalScheduleMixin:
    """Agenda operacional e visoes de programacao do Terminal."""

    def fetch_schedule(self, mode: str, current_day, *, sync_remote: bool = False):
        from datetime import timedelta

        if sync_remote:
            self.sync_schedule_tables()

        schedule_rows: dict[str, list[dict]] = {}
        day_text = current_day.strftime("%d/%m/%Y")
        if mode == "week":
            week_start = current_day - timedelta(days=current_day.weekday())
            week_end = week_start + timedelta(days=6)
            month_text = week_start.strftime("/%m/%Y")
            rows = self.service.fetch_rows("Agendamentos", limit=2000, search_text=month_text)
            rows = self._rows_in_date_range(
                rows,
                ("InicioPrevisto", "DataAgendada", "Data/Hora", "Data prevista"),
                week_start,
                week_end,
            )
            rows.extend(self._suspended_transport_agenda_rows(month_text, start=week_start, end=week_end))
            schedule_rows["Agendamentos"] = _dedupe_rows(rows)
        elif mode == "month":
            month_text = current_day.strftime("/%m/%Y")
            month_start = current_day.replace(day=1)
            next_month = (
                month_start.replace(year=month_start.year + 1, month=1)
                if month_start.month == 12
                else month_start.replace(month=month_start.month + 1)
            )
            month_end = next_month - timedelta(days=1)
            rows = self.service.fetch_rows(
                "Agendamentos",
                limit=2000,
                search_text=month_text,
            )
            rows.extend(self._suspended_transport_agenda_rows(month_text, start=month_start, end=month_end))
            schedule_rows["Agendamentos"] = _dedupe_rows(rows)
        else:
            rows = self.service.fetch_rows(
                "Agendamentos",
                limit=2000,
                search_text=day_text,
            )
            rows.extend(self._suspended_transport_agenda_rows(day_text, start=current_day, end=current_day))
            schedule_rows["Agendamentos"] = _dedupe_rows(rows)
        transport_ids = {
            str(row.get("TransporteId") or "").strip()
            for row in schedule_rows.get("Agendamentos", [])
            if str(row.get("TransporteId") or "").strip()
        }
        if transport_ids:
            transport_rows = self._fetch_transport_rows_by_ids(transport_ids, day_text)
            schedule_rows["Transportes"] = _dedupe_rows(transport_rows)
            existing_transport_ids = {
                str(row.get("TransporteId") or "").strip()
                for row in schedule_rows["Transportes"]
                if str(row.get("TransporteId") or "").strip()
            }
            schedule_rows["Agendamentos"] = [
                row
                for row in schedule_rows.get("Agendamentos", [])
                if str(row.get("TransporteId") or "").strip() in existing_transport_ids
            ]
        else:
            schedule_rows["Transportes"] = []

        def row_provider(table_name: str):
            if table_name in schedule_rows:
                return schedule_rows[table_name]
            # Agenda so precisa de Agendamentos/Transportes ja filtrados.
            return []

        schedule = ScheduleService(row_provider=row_provider)
        events_by_source = {}
        if mode == "week":
            week_start = current_day - timedelta(days=current_day.weekday())
            week_days = [week_start + timedelta(days=offset) for offset in range(7)]
            for source in SCHEDULE_SOURCES:
                events_by_source[source.operation_type or source.table] = schedule.fetch_week_events(
                    source,
                    week_start,
                )
            return {
                "mode": "week",
                "day": current_day,
                "week_start": week_start,
                "week_days": week_days,
                "events_by_source": events_by_source,
                "from_cache": True,
            }

        if mode == "month":
            month_start = current_day.replace(day=1)
            for source in SCHEDULE_SOURCES:
                events_by_source[source.operation_type or source.table] = schedule.fetch_month_events(
                    source,
                    month_start,
                )
            return {
                "mode": "month",
                "day": current_day,
                "month_start": month_start,
                "events_by_source": events_by_source,
                "from_cache": True,
            }

        for source in SCHEDULE_SOURCES:
            events_by_source[source.operation_type or source.table] = schedule.fetch_day_events(
                source,
                current_day,
            )
        return {
            "mode": "day",
            "day": current_day,
            "events_by_source": events_by_source,
            "from_cache": True,
        }

    def _fetch_transport_rows_by_ids(self, transport_ids: set[str], search_text: str) -> list[dict]:
        del search_text
        rows = self._rows_by_values(
            "Transportes",
            ("TransporteId", "NumeroTransporte", "Transporte"),
            transport_ids,
            limit=max(len(transport_ids) * 2, 50),
        )
        indexed = [
            row
            for row in rows
            if str(row.get("TransporteId") or "").strip() in transport_ids
        ]
        found = {str(row.get("TransporteId") or "").strip() for row in indexed}
        missing = transport_ids - found
        for transport_id in missing:
            indexed.extend(
                self.service.fetch_rows("Transportes", limit=10, search_text=transport_id)
            )
        return indexed

    def _rows_in_date_range(rows: list[dict], fields: tuple[str, ...], start, end) -> list[dict]:
        from app.services.appsheet.schedule_service import parse_appsheet_datetime

        result = []
        for row in rows:
            for field in fields:
                parsed = parse_appsheet_datetime(row.get(field))
                if parsed and start <= parsed.date() <= end:
                    result.append(row)
                    break
        return result

    def _suspended_transport_agenda_rows(self, search_text: str, *, start=None, end=None) -> list[dict]:
        from app.services.appsheet.schedule_service import parse_appsheet_datetime

        rows = self.service.fetch_rows(
            "Transportes",
            limit=2000,
            search_text="aguardando agendamento",
        )
        result = []
        for row in rows:
            status = str(row.get("Status") or "").strip().casefold()
            if "aguardando agendamento" not in status:
                continue
            scheduled = self._first_value(row, "DataPrevista", "DataAgendamento")
            if not scheduled:
                continue
            if start is not None and end is not None:
                parsed = parse_appsheet_datetime(scheduled)
                if parsed is None or not (start <= parsed.date() <= end):
                    continue
            elif search_text and search_text not in str(scheduled):
                continue
            item = dict(row)
            item.update(
                {
                    "AgendamentoId": f"SUSP-{row.get('TransporteId') or row.get('NumeroTransporte')}",
                    "InicioPrevisto": scheduled,
                    "DataAgendada": scheduled,
                    "TipoOperacao": row.get("TipoOperacao") or "Carregamento",
                    "Status": "Aguardando Agendamento",
                    "__event_table_name": "Transportes",
                }
            )
            result.append(item)
        return result

    def fetch_programacoes_schedule(
        self,
        mode: str,
        current_day,
        *,
        sync_remote: bool = False,
        range_start=None,
        range_end=None,
        cliente: str | None = None,
    ):
        from datetime import timedelta

        from app.services.appsheet.programacao_schedule import (
            ProgramacaoScheduleService,
            bucket_events_by_days,
            collect_clientes,
            filter_events_by_cliente,
        )

        if sync_remote:
            self.service.sync_tables(["Programações"])

        schedule = ProgramacaoScheduleService(
            row_provider=lambda table: self.service.fetch_rows(
                table,
                limit=2000,
                search_text=current_day.strftime("/%m/%Y")
                if table == "Programações"
                else "",
            )
        )

        week_start = current_day - timedelta(days=current_day.weekday())
        week_days = [week_start + timedelta(days=offset) for offset in range(7)]
        week_end = week_days[-1]

        filter_start = range_start or week_start
        filter_end = range_end or week_end
        if filter_end < filter_start:
            filter_start, filter_end = filter_end, filter_start

        cliente_text = str(cliente or "").strip() or None

        def _with_clients(payload: dict, range_events: list) -> dict:
            payload["clients"] = collect_clientes(range_events)
            payload["range_start"] = filter_start
            payload["range_end"] = filter_end
            payload["cliente"] = cliente_text or ""
            return payload

        # Clientes do combo: sempre do intervalo, antes do filtro de cliente.
        range_events = schedule.fetch_range(filter_start, filter_end)
        available_clients = {
            value.casefold() for value in collect_clientes(range_events)
        }
        if cliente_text and cliente_text.casefold() not in available_clients:
            cliente_text = None

        if mode == "list":
            events = filter_events_by_cliente(range_events, cliente_text)
            return _with_clients(
                {
                    "mode": "list",
                    "day": current_day,
                    "week_start": week_start,
                    "week_days": week_days,
                    "events": events,
                },
                range_events,
            )
        if mode == "status":
            events = filter_events_by_cliente(range_events, cliente_text)
            return _with_clients(
                {
                    "mode": "status",
                    "day": current_day,
                    "week_start": week_start,
                    "week_days": week_days,
                    "events": events,
                },
                range_events,
            )
        if mode == "resources":
            # Grade usa os dias do intervalo (até 31 colunas) ou a semana corrente.
            span_days = (filter_end - filter_start).days + 1
            if 1 <= span_days <= 31:
                grid_days = [
                    filter_start + timedelta(days=offset) for offset in range(span_days)
                ]
            else:
                grid_days = week_days
            events = filter_events_by_cliente(range_events, cliente_text)
            return _with_clients(
                {
                    "mode": "resources",
                    "day": current_day,
                    "week_start": grid_days[0],
                    "week_days": grid_days,
                    "events": events,
                },
                range_events,
            )
        if mode == "week":
            # Intersecta semana visual com o filtro de datas.
            view_start = max(week_start, filter_start)
            view_end = min(week_end, filter_end)
            if view_end < view_start:
                buckets = {day: [] for day in week_days}
            else:
                filtered = filter_events_by_cliente(
                    schedule.fetch_range(view_start, view_end),
                    cliente_text,
                )
                buckets = bucket_events_by_days(filtered, week_days)
            return _with_clients(
                {
                    "mode": "week",
                    "day": current_day,
                    "week_start": week_start,
                    "week_days": week_days,
                    "events": buckets,
                },
                range_events,
            )
        if mode == "month":
            month_start = current_day.replace(day=1)
            if month_start.month == 12:
                next_month = month_start.replace(year=month_start.year + 1, month=1)
            else:
                next_month = month_start.replace(month=month_start.month + 1)
            month_end = next_month - timedelta(days=1)
            view_start = max(month_start, filter_start)
            view_end = min(month_end, filter_end)
            if view_end < view_start:
                buckets = {}
            else:
                filtered = filter_events_by_cliente(
                    schedule.fetch_range(view_start, view_end),
                    cliente_text,
                )
                # Monta buckets só nos dias do mês que intersectam o filtro
                month_days = []
                cursor = month_start
                while cursor <= month_end:
                    month_days.append(cursor)
                    cursor += timedelta(days=1)
                buckets = {
                    day: items
                    for day, items in bucket_events_by_days(filtered, month_days).items()
                    if items
                }
            return _with_clients(
                {
                    "mode": "month",
                    "day": current_day,
                    "month_start": month_start,
                    "events": buckets,
                },
                range_events,
            )

        # day
        if current_day < filter_start or current_day > filter_end:
            day_events: list = []
        else:
            day_events = filter_events_by_cliente(
                schedule.fetch_day(current_day),
                cliente_text,
            )
        return _with_clients(
            {
                "mode": "day",
                "day": current_day,
                "events": day_events,
            },
            range_events,
        )
