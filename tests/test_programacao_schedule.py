import unittest
from datetime import date, datetime

from app.services.appsheet.programacao_schedule import (
    ProgramacaoScheduleService,
    build_programacao_event,
)


class ProgramacaoScheduleTests(unittest.TestCase):
    def test_build_event_uses_nome_cliente_and_dates(self):
        row = {
            "_Id": "abc",
            "Nome Cliente": "MUBEA - 6/7/2026 à 6/7/2026",
            "Cliente": "MUBEA",
            "Data de Carregamento": "06/07/2026",
            "Data de entrega": "06/07/2026",
            "Color": "Verde claro",
            "Situação": "Finalizada",
        }
        event = build_programacao_event(row)
        self.assertIsNotNone(event)
        self.assertEqual(event.title, "MUBEA - 6/7/2026 à 6/7/2026")
        self.assertEqual(event.start.date(), date(2026, 7, 6))
        self.assertEqual(event.table_name, "Programações")
        self.assertEqual(event.color_hex, "#22c55e")

    def test_week_buckets_include_event_day(self):
        rows = [
            {
                "_Id": "1",
                "Nome Cliente": "TEKFOR - 10/7/2026 à 10/7/2026",
                "Data de Carregamento": "10/07/2026",
                "Data de entrega": "10/07/2026",
                "Color": "Laranja",
                "Situação": "Aberta",
            }
        ]
        service = ProgramacaoScheduleService(row_provider=lambda _t: rows)
        week_start = date(2026, 7, 6)  # Monday
        buckets = service.fetch_week(week_start)
        self.assertEqual(len(buckets[date(2026, 7, 10)]), 1)
        self.assertEqual(buckets[date(2026, 7, 10)][0].title.startswith("TEKFOR"), True)


if __name__ == "__main__":
    unittest.main()
