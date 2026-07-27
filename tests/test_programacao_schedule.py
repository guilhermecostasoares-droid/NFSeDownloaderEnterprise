import unittest
from datetime import date, datetime, timedelta

from app.services.appsheet.programacao_schedule import (
    ProgramacaoScheduleService,
    build_programacao_event,
    cliente_label,
    collect_clientes,
    filter_events_by_cliente,
    format_programacao_dates,
    group_events_by_resource,
    group_events_by_status,
    programacao_span_days,
)


class ProgramacaoScheduleTests(unittest.TestCase):
    def test_build_event_uses_cliente_and_date_range(self):
        row = {
            "_Id": "abc",
            "Nome Cliente": "MUBEA - 6/7/2026 à 8/7/2026",
            "Cliente": "MUBEA",
            "Data de Carregamento": "06/07/2026",
            "Data de entrega": "08/07/2026",
            "Color": "Verde claro",
            "Status Execução": "Expedição parcial",
        }
        event = build_programacao_event(row)
        self.assertIsNotNone(event)
        self.assertEqual(event.title, "MUBEA · 06/07/2026 → 08/07/2026")
        self.assertEqual(event.start.date(), date(2026, 7, 6))
        self.assertEqual(event.start, datetime(2026, 7, 6, 0, 0, 0))
        self.assertEqual(event.end, datetime(2026, 7, 8, 23, 59, 59))
        self.assertEqual(event.table_name, "Programações")
        self.assertEqual(event.status, "Expedição parcial")
        self.assertEqual(event.color_hex, "#3b82f6")
        self.assertEqual(cliente_label(row), "MUBEA")
        self.assertEqual(programacao_span_days(event.start.date(), event.end.date()), 3)
        self.assertEqual(
            format_programacao_dates(event.start.date(), event.end.date()),
            "06/07/2026 → 08/07/2026",
        )

    def test_week_buckets_include_multi_day_span(self):
        rows = [
            {
                "_Id": "1",
                "Nome Cliente": "TEKFOR - 10/7/2026 à 12/7/2026",
                "Cliente": "TEKFOR",
                "Data de Carregamento": "10/07/2026",
                "Data de entrega": "12/07/2026",
                "Color": "Laranja",
                "Status Execução": "Pendente de separação",
                "Situação": "Pendente de separação",
            }
        ]
        service = ProgramacaoScheduleService(row_provider=lambda _t: rows)
        week_start = date(2026, 7, 6)  # Monday
        buckets = service.fetch_week(week_start)
        self.assertEqual(len(buckets[date(2026, 7, 10)]), 1)
        self.assertEqual(len(buckets[date(2026, 7, 11)]), 1)
        self.assertEqual(len(buckets[date(2026, 7, 12)]), 1)
        events = service.fetch_range(week_start, week_start + timedelta(days=6))
        self.assertEqual(len(events), 1)
        status_buckets = group_events_by_status(events)
        self.assertTrue(status_buckets)
        resource = group_events_by_resource(events, days=list(buckets.keys()))
        self.assertIn("Sem janela", resource)
        self.assertEqual(len(resource["Sem janela"][date(2026, 7, 10)]), 1)

    def test_collect_clients_alphabetical_and_filter(self):
        rows = [
            {
                "_Id": "2",
                "Cliente": "ZETA",
                "Data de Carregamento": "10/07/2026",
                "Data de entrega": "10/07/2026",
            },
            {
                "_Id": "1",
                "Cliente": "Alpha, Beta",
                "Data de Carregamento": "11/07/2026",
                "Data de entrega": "12/07/2026",
            },
            {
                "_Id": "3",
                "Cliente": "alpha",
                "Data de Carregamento": "15/07/2026",
                "Data de entrega": "15/07/2026",
            },
        ]
        service = ProgramacaoScheduleService(row_provider=lambda _t: rows)
        events = service.fetch_range(date(2026, 7, 10), date(2026, 7, 12))
        clients = collect_clientes(events)
        self.assertEqual(clients, ["Alpha", "Beta", "ZETA"])
        filtered = filter_events_by_cliente(events, "Beta")
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0].record_id, "1")
        outside = service.fetch_range(date(2026, 7, 10), date(2026, 7, 12))
        self.assertEqual(len(filter_events_by_cliente(outside, "alpha")), 1)


if __name__ == "__main__":
    unittest.main()
